import { computed, type Ref, reactive, ref, watch } from "vue";

import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import type { Pane } from "@/shell/panes";
import { useAgentStore } from "@/stores/agent";
import { useCorpusStore } from "@/stores/corpus";
import { usePaperStore } from "@/stores/paper";

import { collect, itemMarker, type Marks, type Span } from "./matches";
import { type Counts, stepLine } from "./words";

export type Marked = "paper" | "agent";

export interface Step {
  pane: Pane;
  // The passage, the item's field or the row the match is in; null when the pane has none.
  slot: number | string | null;
  line: string;
}

const NONE: readonly Span[] = [];

// The search store's marks: spans per pane from the shown result's terms, the counts, and the current match.
export function useMarks(payload: Ref<RetrieveSearchPayload | null>, terms: Ref<readonly string[]>) {
  const paper = usePaperStore();
  const agent = useAgentStore();
  const corpus = useCorpusStore();
  const markItems = itemMarker();
  const stepPane = ref<Pane>("paper");
  const current = reactive<Record<Marked, number | null>>({ paper: null, agent: null });

  const paperMarks = computed<Marks<number> | null>(() => {
    const passages = paper.shown === null ? undefined : paper.entries[paper.shown]?.payload?.passages;
    if (payload.value === null || passages === undefined) return null;
    return collect(passages.map((passage, index) => [index, passage.text] as const), terms.value);
  });
  const agentMarks = computed<Marks<string> | null>(() => (payload.value ? markItems(agent.items, terms.value) : null));
  const counts = computed<Counts>(() => ({
    corpus: payload.value?.results.length ?? null,
    paper: paperMarks.value?.order.length ?? null,
    agent: agentMarks.value?.order.length ?? null,
  }));

  function marksAt(pane: Marked, slot: number | string): { spans: readonly Span[]; current: number | null } {
    const marks = (pane === "paper" ? paperMarks.value : agentMarks.value) as Marks<number | string> | null;
    const at = current[pane];
    const hit = at === null ? undefined : marks?.order[at];
    return { spans: marks?.spans.get(slot) ?? NONE, current: hit?.[0] === slot ? hit[1] : null };
  }

  function forget(): void {
    current.paper = null;
    current.agent = null;
  }

  // In passage or item order, then offset, wrapping; the Corpus steps its active row through the results.
  function step(direction: 1 | -1): Step | null {
    if (payload.value === null) return null;
    const pane = stepPane.value;
    const total = counts.value[pane] ?? 0;
    if (total === 0) return { pane, slot: null, line: stepLine(pane, null, 0) };
    const at = pane === "corpus" ? corpus.active : current[pane];
    const next = at === null || at >= total ? (direction > 0 ? 0 : total - 1) : (at + direction + total) % total;
    if (pane === "corpus") corpus.activate(next);
    else current[pane] = next;
    const slot = pane === "corpus" ? next : (pane === "paper" ? paperMarks.value : agentMarks.value)!.order[next]![0];
    return { pane, slot, line: stepLine(pane, next, total) };
  }

  watch(() => paper.shown, () => (current.paper = null));

  return { stepPane, paperMarks, agentMarks, counts, marksAt, forget, step };
}
