import { reactive } from "vue";

import { Refusal } from "@/api/client";
import type { ReaderFinding } from "@/api/generated/review/reader";
import { writeProblem } from "@/api/problems";
import { getCard, saveCard } from "@/api/profile";
import { fileAgenda, markKnown, moveFindings } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import { patiently } from "@/cards/sources/runs";
import { addTerm, type List, removeTerm, termKey, whereIs } from "@/profiles/cardText";
import { useConsoleStore } from "@/stores/console";
import { useProfileStore } from "@/stores/profile";
import { useStepsStore } from "@/stores/steps";

import { named, readerOf, type Settled } from "./labels";
import { type Left, useReaderLeft } from "./left";
import type { ReaderReads } from "./reads";

// How long the message with its Undo stays.
const SHOWN = 8000;
const BUSY = "another command is filing it";
const NO_LIST = "The reader report is gone, so the list this term came from is not known. Move the term on the card itself, under Profiles.";

// What an Undo takes back: a dismissal by its id, terms by their card.
interface Answer {
  how: Settled;
  id: string;
  card: string;
  terms: readonly string[];
}

// The person's answers to a finding. After each, whether it was taken or refused, the report is read again.
export function readerAnswers(draft: string, reads: ReaderReads) {
  const [profile, lefts, log] = [useProfileStore(), useReaderLeft(), useConsoleStore()];
  const state = reactive({ doing: null as string | null, trouble: null as string | null, done: null as (Answer & { says: string }) | null });
  let timer: ReturnType<typeof setTimeout> | undefined;
  // The agenda being filed again. An accept sent meanwhile is refused, since the file it was confirmed for changes.
  let filing: Promise<unknown> = Promise.resolve();
  // A card as it was before its last terms were marked, and the fingerprint they left it with.
  let before: { card: string; terms: readonly string[]; text: string; expect: string } | null = null;

  // The filed agenda lists what was open when it was filed. An accept files it again on the server; a change of a card
  // does not. With none on file there is none to bring up to date.
  async function agenda(filed: boolean): Promise<void> {
    const steps = useStepsStore();
    if (!filed && steps.drafts[draft]?.entry?.agenda) {
      await (filing = patiently(() => fileAgenda(draft), () => true, BUSY).catch((error: unknown) => {
        state.trouble = `The review agenda was not filed again, so it may still list this: ${writeProblem(error)}`;
      }));
    }
    await steps.refresh(draft);
  }

  async function act(doing: string, verb: string, work: () => Promise<Answer & { says: string } | null>, filed = false): Promise<boolean> {
    clearTimeout(timer);
    Object.assign(state, { doing, trouble: null, done: null });
    let done: typeof state.done = null;
    try {
      await filing;
      done = await work();
      return true;
    } catch (error) {
      log.refused(verb, error, false);
      state.trouble = writeProblem(error);
      return false;
    } finally {
      await reads.load();
      // Shown once the read after it has settled the finding, so Undo has its full time.
      if (done) timer = setTimeout(() => (state.done = null), SHOWN);
      Object.assign(state, { doing: null, done });
      void agenda(filed);
    }
  }

  const title = (card: string) => profile.labelOf(card);

  function dismiss(finding: ReaderFinding): Promise<boolean> {
    const { id, card, line, kind } = finding;
    return act(
      `Dismissing the finding at line ${line}…`,
      "review agenda",
      async () => {
        log.payload(await acceptSources(draft, [id]), false);
        return { how: "dismissed", id, card, terms: [], says: `Dismissed for ${readerOf(kind, title(card))}` };
      },
      true,
    );
  }

  async function mark(card: string, terms: readonly string[]): Promise<Answer & { says: string }> {
    const { text } = await getCard(card);
    // An earlier try marked it and only its answer was lost: this text is not the one before.
    const marked = terms.some((term) => whereIs(text, term) === "free");
    const written = await markKnown(card, terms);
    log.payload(written, false);
    before = marked ? null : { card, terms, text, expect: written.expect };
    return { how: "known", id: "", card, terms, says: `${named(terms)} now under Use freely` };
  }

  // The steps after the copy, each done once whatever stops the next.
  async function carryOn(left: Left): Promise<void> {
    // Moved after all, when only the answer was lost.
    const look = () => void (left.moved ||= Boolean(reads.state.payload?.parts.some((part) => part.card === left.to)));
    const taken = await act(`Giving this draft's findings to ${left.to}…`, "review reader", async () => {
      if (!reads.state.payload) await reads.load();
      look();
      if (!left.moved) {
        await moveFindings(draft, left.from, left.to);
        log.webapp(`This draft's findings for ${left.from} moved to ${left.to}`);
        left.moved = true;
      }
      reads.state.picked = left.to;
      return mark(left.to, left.terms);
    });
    if (taken) return lefts.drop(left);
    look();
    left.says = state.trouble!;
    state.trouble = null;
  }

  // Whether it was answered: false for a sample, which needs a copy first.
  async function knows(finding: ReaderFinding): Promise<boolean> {
    const [card, term] = [finding.card, finding.term!];
    const left = lefts.of(draft).find((one) => one.from === card || one.to === card);
    if (left) {
      if (!left.terms.includes(term)) left.terms.push(term);
      await carryOn(left);
      return true;
    }
    if (!profile.cards) await profile.load();
    if (profile.cards?.find((one) => one.name === card)?.sample) return false;
    await act(`Marking “${term}” as known…`, "profile card knows", () => mark(card, [term]));
    return true;
  }

  async function copied(finding: ReaderFinding, to: string): Promise<void> {
    await profile.load();
    await carryOn(lefts.keep({ draft, from: finding.card, to, terms: [finding.term!], moved: false, says: "" }));
  }

  // The list the card held the term in when the draft was read; null where it held it in neither.
  function listOf(card: string, term: string): List | null {
    const part = reads.state.payload?.parts.find((one) => one.card === card);
    if (!part) throw new Refusal("conflict", "", { reason: "conflict", message: NO_LIST, exit_code: 1 });
    return (["remind", "explain"] as const).find((list) => part.basis[list].some((one) => termKey(one) === termKey(term))) ?? null;
  }

  function without(text: string, card: string, term: string): string {
    const [left, list] = [removeTerm(text, "free", term), listOf(card, term)];
    return list ? addTerm(left, list, term) : left;
  }

  async function forget(card: string, terms: readonly string[]): Promise<void> {
    const now = await getCard(card);
    const untouched = before?.card === card && before.expect === now.expect && before.terms.join() === terms.join();
    await saveCard(card, untouched ? before!.text : terms.reduce((text, term) => without(text, card, term), now.text), now.expect);
    log.webapp(`${terms.join(", ")} taken out of Use freely in ${card}`);
  }

  function undo({ how, id, card, terms }: Answer): Promise<boolean> {
    if (how === "known") return act(`Changing ${title(card)} back…`, "webapp: Save", () => forget(card, terms).then(() => null));
    return act("Bringing the finding back…", "review agenda", async () => (log.payload(await unacceptSources(draft, [id]), false), null), true);
  }

  return { state, dismiss, knows, copied, carryOn, undo, stop: () => clearTimeout(timer) };
}
