import { defineStore } from "pinia";
import { ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { Refusal } from "@/api/client";
import type { SummaryEvent } from "@/api/generated/webapp/agent-event";
import type { PassageRef } from "@/api/query";
import { copyQuery, type PageBody, saveQuery, showQuery } from "@/api/savedQueries";
import { passagesOf } from "@/query/words";
import { useAgentStore } from "@/stores/agent";
import { refOf, useQueryStore } from "@/stores/query";
import { useQuerySummaryStore } from "@/stores/querySummary";

// Save and Copy. The page sends references and a summary's id; the server reads the text of both itself.
export const useQueryKeepStore = defineStore("queryKeep", () => {
  const query = useQueryStore();
  const summary = useQuerySummaryStore();
  const agent = useAgentStore();
  const writing = ref(false);

  function body(refs: PassageRef[], states: readonly SummaryEvent["state"][]): PageBody {
    const { query: q, mode, collection } = query.result!;
    const own = summary.told !== null && states.includes(summary.told.state) ? { tab: agent.tab, summary: summary.told.id } : {};
    return { query: q, mode, ...(collection && { collection: collection.slug }), refs, ...own };
  }

  // Every passage on the page, ticked or not, so the file holds what was shown. False when the page shows
  // another result by the time it is answered: the file is kept, and the page is not told about it.
  async function save(): Promise<boolean> {
    if (summary.saved || writing.value) return false;
    const shown = query.result!;
    writing.value = true;
    query.notice = null;
    const id = query.held?.id;
    const refs = passagesOf(shown.papers).map(refOf);
    try {
      const file = await saveQuery({ ...body(refs, ["writing", "done"]), k: shown.k, ...(id && { id }) });
      if (query.result === shown) query.$patch({ held: file, kept: true, changes: null });
    } catch (error) {
      const lost = await isGone(id);
      if (query.result === shown) {
        query.notice = noticeOf(error);
        if (lost) {
          query.held = null;
          query.notice += " Save again to keep it as a new one.";
        }
      }
    }
    writing.value = false;
    return query.result === shown;
  }

  async function isGone(id: string | undefined): Promise<boolean> {
    if (id === undefined) return false;
    return showQuery(id).then(() => false, (error: unknown) => error instanceof Refusal && error.refusal?.reason === "not_found");
  }

  // A saved query with nothing ticked is copied from its file, so it still can be after its papers were parsed again.
  async function copy(): Promise<void> {
    query.notice = null;
    let text: string;
    try {
      text = await copyQuery(summary.saved && !query.ticked.size ? { id: query.held!.id } : body(query.chosenRefs(), ["done"]));
    } catch (error) {
      query.notice = noticeOf(error);
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      query.copied = true;
    } catch {
      query.notice = "The browser would not copy to the clipboard.";
    }
  }

  return { save, copy };
});
