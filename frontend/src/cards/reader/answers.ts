import { reactive } from "vue";

import type { ReaderFinding } from "@/api/generated/review/reader";
import { writeProblem } from "@/api/problems";
import { fileAgenda, forgetKnown, FORGETS, markKnown } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import { confirmThen } from "@/authored/confirm";
import { patiently } from "@/cards/sources/runs";
import { useConsoleStore } from "@/stores/console";
import { useProfileStore } from "@/stores/profile";
import { useStepsStore } from "@/stores/steps";

import { readerOf, type Settled } from "./labels";
import type { ReaderReads } from "./reads";

// How long the message with its Undo stays.
const SHOWN = 8000;
const BUSY = "another command is filing it";

// What an Undo takes back.
export interface Answer {
  how: Settled["how"];
  id: string;
  card: string;
}

type Done = (Answer & { says: string }) | null;

// The person's answers to a finding. After each, whether it was taken or refused, the report is read again.
export function readerAnswers(draft: string, reads: ReaderReads) {
  const [profile, log] = [useProfileStore(), useConsoleStore()];
  const state = reactive({ doing: null as string | null, trouble: null as string | null, done: null as Done });
  let timer: ReturnType<typeof setTimeout> | undefined;
  // The agenda being filed again. An accept sent meanwhile is refused, since the file it was confirmed for changes.
  let filing: Promise<unknown> = Promise.resolve();

  // The filed agenda lists what was open when it was filed. An accept files it again on the server; a word does not.
  // With none on file there is none to bring up to date.
  async function agenda(filed: boolean): Promise<void> {
    const steps = useStepsStore();
    if (!filed && steps.drafts[draft]?.entry?.agenda) {
      await (filing = patiently(() => fileAgenda(draft), () => true, BUSY).catch((error: unknown) => {
        state.trouble = `The review agenda was not filed again, so it may still list this: ${writeProblem(error)}`;
      }));
    }
    await steps.refresh(draft);
  }

  async function act(doing: string, verb: string, work: () => Promise<Done>, filed = false): Promise<void> {
    clearTimeout(timer);
    Object.assign(state, { doing, trouble: null, done: null });
    let done: Done = null;
    try {
      await filing;
      done = await work();
    } catch (error) {
      log.refused(verb, error, false, "list");
      state.trouble = writeProblem(error, "list");
    } finally {
      await reads.load();
      // Shown once the read after it has settled the finding, so Undo has its full time.
      if (done) timer = setTimeout(() => (state.done = null), SHOWN);
      Object.assign(state, { doing: null, done });
      void agenda(filed);
    }
  }

  function dismiss({ id, card, line, kind }: ReaderFinding): Promise<void> {
    return act(
      `Dismissing the finding at line ${line}…`,
      "review agenda",
      async () => {
        log.payload(await acceptSources(draft, [id]), false);
        return { how: "dismissed", id, card, says: `Dismissed for ${readerOf(kind, profile.readerOf(card))}` };
      },
      true,
    );
  }

  function knows({ id, card, term }: ReaderFinding): Promise<void> {
    return act(`Marking “${term}” as known…`, "review reader", async () => {
      const found = await markKnown(draft, card, id);
      log.payload(found, false);
      // Known already, it is not this press that an Undo would take back.
      return found.marked.changed ? { how: "known", id, card, says: `“${term}” is now known in this draft` } : null;
    });
  }

  function undo({ how, id, card }: Answer): Promise<void> {
    if (how === "known") return act("Taking the word off…", "review reader", async () => (log.payload(await forgetKnown(draft, card, id), false), null));
    return act("Bringing the finding back…", "review agenda", async () => (log.payload(await unacceptSources(draft, [id]), false), null), true);
  }

  // The word is on an earlier chapter's list, which other chapters read too: the server's question names that chapter.
  async function forgetThere({ card, term }: ReaderFinding, there: string): Promise<void> {
    let gone;
    try {
      gone = await confirmThen(FORGETS, { draft: there, card, forgets: term }, { action: "Remove it there" });
    } catch (error) {
      state.trouble = writeProblem(error, "list");
      return;
    }
    if (gone) await act("Reading the report again…", "review reader", async () => null);
  }

  return { state, dismiss, knows, undo, forgetThere, stop: () => clearTimeout(timer) };
}
