import { useRoute, useRouter } from "vue-router";

import { focusPane, type Pane } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

// What a pane's shortcut does: bring the pane into view on any tier, then focus it.
export function useShowPane(): (pane: Pane) => Promise<void> {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const route = useRoute();
  const router = useRouter();
  return async (pane) => {
    if (layout.tier === "narrow") await router.replace({ query: { ...route.query, pane } });
    else if (pane === "corpus" && layout.tier === "medium") shell.corpusDrawerOpen = true;
    else if (pane !== "paper") layout.setCollapsed(pane, false);
    // A frame, not a tick: Reka shows a tab or a sheet some ticks after its state changes.
    await new Promise((done) => requestAnimationFrame(done));
    focusPane(pane);
  };
}
