import { type RouteLocationNamedRaw, useRoute, useRouter } from "vue-router";

import { type ExplorerQuery, toQuery } from "@/explorer/query";
import { popupDepth, stepBack } from "@/panes/stepBack";
import { useExplorerStore } from "@/stores/explorer";

// The explorer's state lives in its URL: every change writes it by replace, so typing adds no history entry. The
// Ledger keeps its own path; every other view's change is a search.
export function useExplorer() {
  const explorer = useExplorerStore();
  const route = useRoute();
  const router = useRouter();

  // The popup, `view`, and the paper read in it, `read`, stay only while the same row is chosen.
  function change(patch: Partial<ExplorerQuery>): Promise<unknown> {
    const query = toQuery({ ...explorer.query, ...patch });
    const { view, read, sel } = route.query;
    const open = view !== undefined && query.sel === sel ? { view, ...(read && { read }) } : {};
    return router.replace({ name: route.name === "ledger" ? "ledger" : "search", query: { ...query, ...open } });
  }

  return {
    explorer,
    change,
    // The choice is written first, by replace, so the entry the popup goes back to has the same row chosen.
    async open(citekey: string, over: "details" | "paper" = "details"): Promise<void> {
      if (route.query.sel !== citekey) await change({ sel: citekey });
      const query = { ...route.query, sel: citekey, view: "detail", ...(over === "paper" && { read: citekey }) };
      await router.push({ path: route.path, query, state: { popup: 1 } });
    },
    close(): void {
      const query = Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "view" && name !== "read"));
      const by = popupDepth(router);
      if (by) stepBack(router, by, { path: route.path, query });
      else void router.replace({ path: route.path, query });
    },
    // The reader's page with this list as its results; read as the popup shows, for its way back.
    pageOf(citekey: string): RouteLocationNamedRaw {
      return { name: "paper", params: { citekey }, query: toQuery({ ...explorer.query, sel: citekey }), state: { popup: popupDepth(router) + 1, list: route.name === "ledger" ? "ledger" : "search" } };
    },
  };
}
