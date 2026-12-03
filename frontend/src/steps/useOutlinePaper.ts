import { computed, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";

import { focusPane } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";

// The Outline step's open paper is its `?paper=`, so a reload or a link keeps it.
export function useOutlinePaper() {
  const route = useRoute();
  const router = useRouter();
  const layout = useLayoutStore();
  const paper = computed(() => (typeof route.query.paper === "string" && route.query.paper ? route.query.paper : null));

  async function openPaper(citekey: string): Promise<void> {
    await router.replace({ path: route.path, query: { ...route.query, paper: citekey } });
    if (layout.tier === "wide") return;
    await nextTick();
    await new Promise((done) => requestAnimationFrame(done));
    focusPane("paper");
  }

  function closePaper(): void {
    void router.replace({ path: route.path, query: { ...route.query, paper: undefined } });
  }

  return { paper, openPaper, closePaper };
}
