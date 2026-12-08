import { useRoute, useRouter } from "vue-router";

import { DEFAULTS, type SidePane } from "@/layout/sizes";
import { focusPane } from "@/shell/panes";
import { SCREENS, tabOf } from "@/shell/screens";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

function isSide(pane: string): pane is SidePane {
  return pane in DEFAULTS;
}

// What a pane's shortcut does: bring the pane into view on any tier, then focus it.
export function useShowPane(): (pane: string) => Promise<void> {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const route = useRoute();
  const router = useRouter();
  return async (pane) => {
    if (layout.tier === "narrow") await router.replace({ path: route.path, query: { ...route.query, pane: tabOf(pane, layout.screen) } });
    else if (pane === SCREENS[layout.screen].side && layout.tier === "medium") shell.corpusDrawerOpen = true;
    else if (isSide(pane)) layout.setCollapsed(pane, false);
    // A frame, not a tick: Reka shows a tab or a sheet some ticks after its state changes.
    await new Promise((done) => requestAnimationFrame(done));
    focusPane(pane);
  };
}
