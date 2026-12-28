import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { askedOnceMore, notReady, showAgent } from "@/agent/ready";
import type { SummaryEvent } from "@/api/generated/webapp/agent-event";
import { askSummary } from "@/api/query";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { passagesOf } from "@/query/words";
import { useAgentStore } from "@/stores/agent";
import { type SavedSummary, useQueryStore } from "@/stores/query";

const WORDS_KEY = "chitragupta.query.words";

// The agent's summary of the query on screen: asked for here, told by the agent's stream, or held by the saved file.
export const useQuerySummaryStore = defineStore("querySummary", () => {
  const query = useQueryStore();
  const agent = useAgentStore();
  const asking = ref(false);
  const hidden = ref(new Set<string>());

  const kept = ref(readItem(storageOf(window, "localStorage"), WORDS_KEY));
  // The length to ask for: the last one chosen in this browser, while the server still takes it.
  const words = computed<number | null>(() => {
    const range = query.lengths;
    if (range === null) return null;
    const wanted = Number(kept.value);
    const taken = wanted >= range.min && wanted <= range.max && (wanted - range.min) % range.step === 0;
    return taken ? wanted : range.default;
  });

  function setWords(chosen: number): void {
    kept.value = String(chosen);
    writeItem(storageOf(window, "localStorage"), WORDS_KEY, kept.value);
  }

  // The last summary asked for of the query on screen, written from passages it shows: also one a reload finds still being written.
  const told = computed<SummaryEvent | null>(() => {
    const shown = query.result;
    if (shown === null) return null;
    const digests = new Set(passagesOf(shown.papers).map((passage) => passage.digest));
    const ofThis = (found: SummaryEvent) => found.query === shown.query && found.mode === shown.mode && found.collection === (shown.collection?.slug ?? null);
    return Object.values(agent.summaries).findLast((found) => ofThis(found) && found.given.every((ref) => digests.has(ref.digest))) ?? null;
  });
  const summary = computed<SummaryEvent | SavedSummary | null>(() => {
    if (told.value !== null) return hidden.value.has(told.value.id) ? null : told.value;
    const filed = query.held?.summary ?? null;
    return filed !== null && !hidden.value.has(query.held!.id) ? filed : null;
  });
  // Whether the file holds the summary on screen: the server filed it, or a save took it.
  const filed = computed(() => query.held !== null && (told.value === null || told.value.saved === query.held.id || (told.value.state === "done" && told.value.text === query.held.summary?.text)));
  // Nothing on screen is missing from the file.
  const saved = computed(() => query.kept && (filed.value || told.value!.state !== "done"));

  const cannotAsk = computed<string | null>(() => {
    return notReady(asking.value) ?? (agent.holding !== null ? "The conversation is handed a draft. Take it back first." : null);
  });

  async function ask(): Promise<void> {
    const { query: q, mode, collection } = query.result!;
    // Only a file that holds these results takes their summary.
    const into = query.kept ? { saved: query.held!.id } : {};
    await askSummary(agent.tab, { query: q, mode, ...(collection && { collection: collection.slug }), refs: query.chosenRefs(), ...(words.value !== null && { words: words.value }), ...into }, agent.choice);
  }

  async function summarise(): Promise<void> {
    if (cannotAsk.value !== null) return;
    asking.value = true;
    query.notice = null;
    showAgent();
    try {
      await askedOnceMore(ask);
    } catch (error) {
      query.notice = noticeOf(error);
    }
    asking.value = false;
  }

  function hide(): void {
    hidden.value.add(told.value?.id ?? query.held!.id);
  }

  return { told, words, setWords, summary, filed, saved, cannotAsk, summarise, hide };
});
