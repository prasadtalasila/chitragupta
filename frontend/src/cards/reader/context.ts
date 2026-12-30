import { type InjectionKey, reactive, toRefs, watch } from "vue";

import type { GlossaryLine, ReaderFinding } from "@/api/generated/review/reader";
import { perDraft } from "@/cards/perDraft";
import { settledBy } from "@/cards/settled";
import { useOutsideChanges } from "@/cards/sources/outside";
import type { CardRow } from "@/cards/types";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useProfileStore } from "@/stores/profile";

import { type Answer, readerAnswers } from "./answers";
import { fixAsk, glossaryAsk } from "./ask";
import { onReading } from "./filed";
import { type Settled, settledSays } from "./labels";
import { keyOf, READER_NAME, readerReads, type ReaderSource } from "./reads";

export { keyOf, READER_NAME, type ReaderSource } from "./reads";

export interface ReaderRow extends CardRow {
  finding: ReaderFinding;
  state: "open" | Settled["how"];
  why: Settled | null;
  edited: boolean;
}

function createShared(draft: string, enabled: boolean) {
  const views = new Set<ReaderSource>();
  const reads = readerReads(draft, views);
  const answers = readerAnswers(draft, reads);
  onReading(() => enabled && void reads.load());
  const quiet = useOutsideChanges({ draft, enabled }, ["reader"], () => void reads.load());
  function stop(): void {
    reads.end();
    answers.stop();
    quiet();
  }
  return { views, reads, answers, stop };
}

const useSharedReader = perDraft<ReaderSource, ReturnType<typeof createShared>>(createShared);

const answerOf = ({ finding, why }: ReaderRow): Answer => ({ how: why!.how, id: finding.id, card: finding.card });

export function readerContext(source: ReaderSource) {
  const { reads, answers } = useSharedReader(source);
  const [profile, fill] = [useProfileStore(), useFillPrompt()];

  // Edited since the cards were placed: not yet saved, or saved and not yet read again.
  const settled = (finding: ReaderFinding) => settledBy(source.editor!.unsaved(READER_NAME, keyOf(finding)), source.editor!.saved(READER_NAME, keyOf(finding)));
  function rows(): Pick<ReaderRow, "finding" | "state" | "why" | "edited" | "settled" | "answered">[] {
    void source.revision;
    if (!source.editor) return [];
    return reads.findings.value.map((finding) => {
      const [why, edited] = [reads.state.payload!.settled[finding.id] ?? null, settled(finding)];
      const says = why && settledSays(why, finding, profile.readerOf(finding.card));
      return { finding, state: why?.how ?? "open", why, edited: edited !== null, settled: edited ?? says, answered: edited === null && why !== null };
    });
  }

  watch(() => source.enabled && source.reads, (now) => now && reads.join(source), { immediate: true });
  watch(() => source.saves, () => void reads.load());

  return reactive({
    ...toRefs(reads.state),
    ...toRefs(answers.state),
    states: reads.states,
    now: reads.now,
    parts: reads.parts,
    rows,
    load: reads.load,
    title: (card: string) => profile.labelOf(card),
    reader: (card: string) => profile.readerOf(card),
    // Whether Reader knows this would settle it.
    teachable: ({ kind, term }: ReaderFinding) => kind === "wording" && term !== null,
    // Whether this draft settled it: a word an earlier chapter marked goes from there, and one on the card, from the card.
    undoable: ({ why }: ReaderRow) => why?.how === "dismissed" || why?.by === "draft",
    dismiss: answers.dismiss,
    knows: answers.knows,
    forgetThere: answers.forgetThere,
    undo: answers.undo,
    undoRow: (row: ReaderRow) => answers.undo(answerOf(row)),
    fix: (finding: ReaderFinding) => fill(fixAsk(source.draft, finding), "Request added to the prompt"),
    addLine: (line: GlossaryLine) => fill(glossaryAsk(source.draft, line), "Request added to the prompt"),
  });
}

export type ReaderContext = ReturnType<typeof readerContext>;
export const READER: InjectionKey<ReaderContext> = Symbol("reader cards");
