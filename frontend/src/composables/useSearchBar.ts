import { computed, type ComputedRef, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";

import { focusSearchBox, isSearchBox } from "@/search/focus";
import { mainTab, SCREENS, shownTab, tabOf } from "@/shell/screens";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

// The one search box, wherever it is drawn. `shown`: the narrow tier's bar is in view, not behind another tab.
export function useSearchBar(): { shown: ComputedRef<boolean>; show(): Promise<void> } {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const route = useRoute();
  const router = useRouter();

  const inFront = computed(() => shownTab(layout.screen, route.query.pane) === mainTab(layout.screen));
  const shown = computed(() => shell.searchOpen && inFront.value);

  async function show(): Promise<void> {
    // The drawer is modal: focus cannot leave it while it is open.
    shell.corpusDrawerOpen = false;
    if (layout.tier === "narrow") {
      shell.searchOpen = true;
      if (!inFront.value) await router.replace({ path: route.path, query: { ...route.query, pane: tabOf(SCREENS[layout.screen].flex, layout.screen) } });
      // Without a frame's wait where none is needed: a phone raises its keyboard only for a focus within the tap.
      await nextTick();
      focusSearchBox();
      if (isSearchBox(document.activeElement)) return;
    }
    await new Promise((done) => requestAnimationFrame(done));
    focusSearchBox();
  }

  return { shown, show };
}
