import { useRoute, useRouter } from "vue-router";

import { parseQuery, rowsKey, toQuery } from "@/explorer/query";
import { useShellStore } from "@/stores/shell";

// R1's ways back to the explorer URL its query names. When the previous history entry is that list the page goes
// back, so Back and ← Results never disagree, and the shell then selects the open paper; otherwise it pushes, and a
// paper reached from quick-find still has a way back. A paper opened from the Query page goes back there.
export function useWayBack(): () => Promise<void> {
  const route = useRoute();
  const router = useRouter();
  const shell = useShellStore();
  return async () => {
    const state = parseQuery(route.query);
    const target = { name: "search", query: toQuery({ ...state, sel: String(route.params.citekey) }) };
    const came = shell.readerFrom;
    if (shell.readerFromQuery || (came !== null && rowsKey(parseQuery(came)) === rowsKey(state))) router.back();
    else await router.push(target);
  };
}
