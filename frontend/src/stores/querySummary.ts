import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { Refusal } from "@/api/client";
import type { SummaryEvent } from "@/api/generated/webapp/agent-event";
import { askSummary } from "@/api/query";
import { passagesOf } from "@/query/words";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { type SavedSummary, useQueryStore } from "@/stores/query";

// The agent's summary of the query on screen: asked for here, told by the agent's stream, or held by the saved file.
export const useQuerySummaryStore = defineStore("querySummary", () => {
  const query = useQueryStore();
  const agent = useAgentStore();
  const asking = ref(false);
  const hidden = ref(new Set<string>());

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
    if (useConnectionStore().link !== "connected" || (agent.view !== "empty" && agent.view !== "conversation")) return "The agent is not connected.";
    if (agent.waiting) return "Answer the agent's question first.";
    if (agent.running || agent.sending || asking.value) return "The agent is busy. Wait for it, or stop it.";
    return agent.session!.binding ? "The conversation is handed a draft. Take it back first." : null;
  });

  async function ask(once: boolean): Promise<void> {
    const { query: q, mode, collection } = query.result!;
    // Only a file that holds these results takes their summary.
    const into = query.kept ? { saved: query.held!.id } : {};
    try {
      await askSummary(agent.tab, { query: q, mode, ...(collection && { collection: collection.slug }), refs: query.chosenRefs(), ...into }, agent.choice);
    } catch (error) {
      // The server let the tab's session go: attach afresh, then ask once more, as a prompt does.
      if (!once || !(error instanceof Refusal) || error.code !== "404") throw error;
      await agent.attach();
      await ask(false);
    }
  }

  async function summarise(): Promise<void> {
    if (cannotAsk.value !== null) return;
    asking.value = true;
    query.notice = null;
    const layout = useLayoutStore();
    if (layout.tier !== "narrow") layout.setCollapsed("agent", false);
    try {
      await ask(true);
    } catch (error) {
      query.notice = noticeOf(error);
    }
    asking.value = false;
  }

  function hide(): void {
    hidden.value.add(told.value?.id ?? query.held!.id);
  }

  return { told, summary, filed, saved, cannotAsk, summarise, hide };
});
