import { defineStore } from "pinia";
import { computed, ref, watch } from "vue";

import { collect, type Marks, type Span } from "@/search/matches";
import { stepLine } from "@/search/words";
import { usePaperStore } from "@/stores/paper";

export interface Step {
  // The passage the match is in; null when the paper has none.
  slot: number | null;
  line: string;
}

const NONE: readonly Span[] = [];

// The words a keyword query found, marked in the paper opened from it.
export const useMarksStore = defineStore("marks", () => {
  const paper = usePaperStore();
  const terms = ref<readonly string[]>([]);
  const current = ref<number | null>(null);
  const active = computed(() => terms.value.length > 0);

  const marks = computed<Marks<number> | null>(() => {
    const passages = paper.shown === null ? undefined : paper.entries[paper.shown]?.payload?.passages;
    if (!active.value || passages === undefined) return null;
    return collect(passages.map((passage, index) => [index, passage.text] as const), terms.value);
  });
  const count = computed(() => marks.value?.order.length ?? null);

  function marksAt(slot: number): { spans: readonly Span[]; current: number | null } {
    const hit = current.value === null ? undefined : marks.value?.order[current.value];
    return { spans: marks.value?.spans.get(slot) ?? NONE, current: hit?.[0] === slot ? hit[1] : null };
  }

  function show(words: readonly string[]): void {
    terms.value = words;
    current.value = null;
  }

  function clear(): void {
    show([]);
  }

  // In passage order, then offset, wrapping.
  function step(direction: 1 | -1): Step | null {
    if (!active.value) return null;
    const total = count.value ?? 0;
    if (total === 0) return { slot: null, line: stepLine(null, 0) };
    const at = current.value;
    const next = at === null || at >= total ? (direction > 0 ? 0 : total - 1) : (at + direction + total) % total;
    current.value = next;
    return { slot: marks.value!.order[next]![0], line: stepLine(next, total) };
  }

  watch(() => paper.shown, () => (current.value = null), { flush: "sync" });

  return { terms, active, count, marksAt, show, clear, step };
});
