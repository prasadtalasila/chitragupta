import { computed, reactive } from "vue";

import type { ReaderFinding } from "@/api/generated/review/reader";
import { writeProblem } from "@/api/problems";
import { fileAgenda, forgetKnown, FORGETS, markKnown } from "@/api/reader";
import { confirmThen } from "@/authored/confirm";
import { type Accepted, useAccepting } from "@/cards/accepting";
import { patiently } from "@/cards/runs";
import { useProfileStore } from "@/stores/profile";
import { useStepsStore } from "@/stores/steps";

import { readerOf, type Settled } from "./labels";
import type { ReaderReads } from "./reads";

const BUSY = "another command is filing it";

interface Answer extends Accepted {
  says: string;
}
const blank = () => ({ busy: false, trouble: null as string | null, accepted: null as Answer | null });

// The person's answers to a finding: a dismissal, or a word the reader knows. After each, whether it was taken or
// refused, the report is read again.
export function readerAnswers(draft: string, reads: ReaderReads) {
  const profile = useProfileStore();
  const states = { dismissed: reactive(blank()), known: reactive(blank()) };
  const own = reactive({ doing: null as string | null, trouble: null as string | null });
  // The agenda being filed again. An accept sent meanwhile is refused, since the file it was confirmed for changes.
  let filing: Promise<unknown> = Promise.resolve();
  // Whether the word marked last was already there, so that no Undo is offered for a press that changed nothing.
  let there = false;

  const cardOf = (id: string) => reads.state.payload!.findings.find((one) => one.id === id)!.card;
  const answers = {
    dismissed: useAccepting<Answer>({ draft, state: states.dismissed, reread: () => reread("dismissed") }),
    known: useAccepting<Answer>({
      draft,
      state: states.known,
      reread: () => reread("known"),
      record: {
        verb: "review reader",
        accept: async (_, [id]) => {
          const found = await markKnown(draft, cardOf(id!), id!);
          there = !found.marked.changed;
          return found;
        },
        unaccept: (_, [id]) => forgetKnown(draft, cardOf(id!), id!),
      },
    }),
  };

  async function reread(how: Settled["how"]): Promise<void> {
    if (how === "known" && there) states.known.accepted = null;
    await reads.load();
    answers[how].settled();
  }

  // The filed agenda lists what was open when it was filed. An accept files it again on the server; a word does not.
  // With none on file there is none to bring up to date.
  async function agenda(filed: boolean): Promise<void> {
    const steps = useStepsStore();
    if (!filed && steps.drafts[draft]?.entry?.agenda) {
      await (filing = patiently(() => fileAgenda(draft), () => true, BUSY).catch((error: unknown) => {
        own.trouble = `The review agenda was not filed again, so it may still list this: ${writeProblem(error)}`;
      }));
    }
    await steps.refresh(draft);
  }

  function clear(): void {
    own.trouble = states.dismissed.trouble = states.known.trouble = null;
  }

  async function act(doing: string, how: Settled["how"], work: () => Promise<void>): Promise<void> {
    clear();
    own.doing = doing;
    try {
      await filing;
      await work();
      if (states[how].trouble) await reads.load();
    } finally {
      own.doing = null;
    }
    void agenda(how === "dismissed");
  }

  // One message at a time: the last answer's.
  function answer(doing: string, how: Settled["how"], { id, line }: ReaderFinding, says: string): Promise<void> {
    states.dismissed.accepted = states.known.accepted = null;
    return act(doing, how, () => answers[how].accept([id], { line, ids: [id], says }));
  }

  const dismiss = (finding: ReaderFinding) => answer(`Dismissing the finding at line ${finding.line}…`, "dismissed", finding, `Dismissed for ${readerOf(finding.kind, profile.readerOf(finding.card))}`);
  const knows = (finding: ReaderFinding) => answer(`Marking “${finding.term}” as known…`, "known", finding, `“${finding.term}” is now known in this draft`);

  const back = (how: Settled["how"], work: () => Promise<void>) => act(how === "known" ? "Taking the word off…" : "Bringing the finding back…", how, work);
  const undoRow = (how: Settled["how"], { id }: ReaderFinding) => back(how, () => answers[how].unaccept([id]));
  function undo(): Promise<void> {
    const how = states.known.accepted ? "known" : "dismissed";
    return back(how, () => answers[how].undo());
  }

  // As scope.md writes it: these words at its end would otherwise name the word in another sense.
  const asWritten = (term: string) => term.replace(/ (\\*)(?=\(in another sense\)$)/, " $1\\");

  // The word is on an earlier chapter's list, which other chapters read too: the server's question names that chapter.
  async function forgetThere({ card, term }: ReaderFinding, chapter: string): Promise<void> {
    let gone;
    try {
      gone = await confirmThen(FORGETS, { draft: chapter, card, forgets: asWritten(term!) }, { action: "Remove it there" });
    } catch (error) {
      own.trouble = writeProblem(error);
      return;
    }
    if (gone) await act("Reading the report again…", "known", () => reads.load());
  }

  return {
    state: {
      doing: computed(() => own.doing),
      trouble: computed({ get: () => own.trouble ?? states.dismissed.trouble ?? states.known.trouble, set: clear }),
      // Shown once the read after it has settled the finding.
      done: computed(() => (own.doing ? null : (states.known.accepted ?? states.dismissed.accepted))),
    },
    dismiss,
    knows,
    undo,
    undoRow,
    forgetThere,
    stop: () => (answers.dismissed.stop(), answers.known.stop()),
  };
}
