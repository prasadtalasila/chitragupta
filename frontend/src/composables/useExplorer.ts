import { useRoute, useRouter } from "vue-router";

import { type ExplorerQuery, toQuery } from "@/explorer/query";
import { useExplorerStore } from "@/stores/explorer";

// The explorer's state lives in its URL: every change writes it by replace, so typing adds no history entry. The
// Ledger keeps its own path; every other view's change is a search.
export function useExplorer() {
  const explorer = useExplorerStore();
  const route = useRoute();
  const router = useRouter();

  function change(patch: Partial<ExplorerQuery>): Promise<unknown> {
    return router.replace({ name: route.name === "ledger" ? "ledger" : "search", query: toQuery({ ...explorer.query, ...patch }) });
  }

  function open(citekey: string): Promise<unknown> {
    return router.push({ name: "paper", params: { citekey }, query: toQuery({ ...explorer.query, sel: citekey }) });
  }

  return { explorer, change, open };
}
