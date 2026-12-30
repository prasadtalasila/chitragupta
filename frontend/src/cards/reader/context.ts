import { computed, type InjectionKey, reactive, toRefs, watch } from "vue";

import type { GlossaryLine, ReaderFinding } from "@/api/generated/review/reader";
import { perDraft } from "@/cards/perDraft";
import { settledBy } from "@/cards/settled";
import { useOutsideChanges } from "@/cards/sources/outside";
import type { CardRow } from "@/cards/types";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useAgentStore } from "@/stores/agent";
import { useProfileStore } from "@/stores/profile";

import { readerAnswers } from "./answers";
import { fixAsk, glossaryAsk } from "./ask";
import { type Settled, settledSays } from "./labels";
import { useReaderLeft } from "./left";
import { keyOf, READER_NAME, readerReads, type ReaderSource } from "./reads";

export { keyOf, READER_NAME, type ReaderSource } from "./reads";

export interface ReaderRow extends CardRow {
  finding: ReaderFinding;
  state: "open" | Settled;
  edited: boolean;
}

// `--brief` files nothing; the lookahead stays within its own command, whose line a backslash may carry on.
const FILES = /\breview reader\b(?!(?:\\\r?\n|[^;&|\n])*--brief)/;

function createShared(draft: string, enabled: boolean) {
  const agent = useAgentStore();
  const views = new Set<ReaderSource>();
  const reads = readerReads(draft, views);
  const answers = readerAnswers(draft, reads);
  // A subagent's commands are items too.
  const filed = computed(() => agent.items.filter((item) => item.kind === "command" && item.result?.ok && FILES.test(item.subject)).length);
  watch(filed, (now, before) => enabled && now > before && void reads.load());
  const quiet = useOutsideChanges({ draft, enabled }, ["reader"], () => void reads.load());
  function stop(): void {
    reads.end();
    answers.stop();
    quiet();
  }
  return { views, reads, answers, stop };
}

const useSharedReader = perDraft<ReaderSource, ReturnType<typeof createShared>>(createShared);

export function readerContext(source: ReaderSource) {
  const { reads, answers } = useSharedReader(source);
  const [profile, lefts, fill] = [useProfileStore(), useReaderLeft(), useFillPrompt()];
  // The finding a copy of its sample is asked for, and whether the dialog asking is open.
  const own = reactive({ copying: null as ReaderFinding | null, asking: false });

  // Edited since the cards were placed: not yet saved, or saved and not yet read again.
  const settled = (finding: ReaderFinding) => settledBy(source.editor!.unsaved(READER_NAME, keyOf(finding)), source.editor!.saved(READER_NAME, keyOf(finding)));
  const answer = (finding: ReaderFinding, how: Settled) => settledSays(how, finding, profile.labelOf(finding.card));
  function rows(): Pick<ReaderRow, "finding" | "state" | "edited" | "settled" | "answered">[] {
    void source.revision;
    if (!source.editor) return [];
    return reads.findings.value.map((finding) => {
      const [how, edited] = [reads.state.payload!.settled[finding.id], settled(finding)];
      return { finding, state: how ?? "open", edited: edited !== null, settled: edited ?? (how ? answer(finding, how) : null), answered: edited === null && how !== undefined };
    });
  }

  watch(() => source.enabled && source.reads, (now) => now && reads.join(source), { immediate: true });
  watch(() => source.saves, () => void reads.load());

  const usable = computed(() => reads.now.value?.why !== "card gone" && reads.now.value?.why !== "card unreadable");
  const isSample = (card: string) => Boolean(profile.cards?.find((one) => one.name === card)?.sample);

  return reactive({
    ...toRefs(reads.state),
    ...toRefs(answers.state),
    ...toRefs(own),
    states: reads.states,
    now: reads.now,
    parts: reads.parts,
    left: computed(() => lefts.of(source.draft)),
    rows,
    load: reads.load,
    title: (card: string) => profile.labelOf(card),
    // Whether Reader knows this would settle it.
    teachable: ({ kind, term }: ReaderFinding) => kind === "wording" && term !== null && usable.value,
    undoable: ({ finding, state }: ReaderRow) => state === "dismissed" || (usable.value && !isSample(finding.card)),
    dismiss: answers.dismiss,
    knows: async (finding: ReaderFinding) => {
      if (!(await answers.knows(finding))) Object.assign(own, { copying: finding, asking: true });
    },
    copied: (to: string) => answers.copied(own.copying!, to),
    carryOn: answers.carryOn,
    leave: lefts.drop,
    undo: answers.undo,
    undoRow: ({ finding, state }: ReaderRow) => answers.undo({ how: state as Settled, id: finding.id, card: finding.card, terms: [finding.term!] }),
    fix: (finding: ReaderFinding) => fill(fixAsk(source.draft, finding), "Request added to the prompt"),
    addLine: (line: GlossaryLine) => fill(glossaryAsk(source.draft, line), "Request added to the prompt"),
  });
}

export type ReaderContext = ReturnType<typeof readerContext>;
export const READER: InjectionKey<ReaderContext> = Symbol("reader cards");
