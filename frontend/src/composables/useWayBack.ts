import { useRoute, useRouter } from "vue-router";

import { parseQuery, rowsKey, toQuery } from "@/explorer/query";
import { popupDepth, stepBack } from "@/panes/stepBack";
import { useShellStore } from "@/stores/shell";

// R1's ways back to the explorer URL its query names, with the open paper selected. When that list is in the history
// the page goes back to it, past the popup it was opened from, which the browser's own Back shows again; otherwise it
// pushes, and a paper reached from quick-find still has a way back. A paper opened from the Query page goes back there.
export function useWayBack(): () => Promise<void> {
  const route = useRoute();
  const router = useRouter();
  const shell = useShellStore();
  return async () => {
    const state = parseQuery(route.query);
    const query = toQuery({ ...state, sel: String(route.params.citekey) });
    const came = shell.readerFrom;
    if (shell.readerFromQuery) router.back();
    else if (came !== null && rowsKey(parseQuery(came.query)) === rowsKey(state)) stepBack(router, popupDepth(router) || 1, { name: came.name, query });
    // A reload forgets where the paper was opened from, and its history entry does not.
    else await router.push({ name: router.options.history.state.list === "ledger" ? "ledger" : "search", query });
  };
}
