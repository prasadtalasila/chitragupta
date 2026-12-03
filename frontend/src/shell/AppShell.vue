<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch, watchEffect } from "vue";
import { RouterView, useRoute, useRouter } from "vue-router";

import { agentKey } from "@/agent/keys";
import { useHelp } from "@/composables/useHelp";
import { useSearchKeys } from "@/composables/useSearchKeys";
import { useShellWidth } from "@/composables/useShellWidth";
import { useShortcuts } from "@/composables/useShortcuts";
import { useShowPane } from "@/composables/useShowPane";
import { useStepping } from "@/composables/useStepping";
import { parseQuery, rowsKey, toQuery } from "@/explorer/query";
import type { Action } from "@/keys/shortcuts";
import AgentPane from "@/panes/AgentPane.vue";
import { passageKey } from "@/paper/keys";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { hostId } from "./panes";
import { SCREENS, screenOf } from "./screens";
import StatusBar from "./StatusBar.vue";
import TopBar from "./TopBar.vue";

// Loaded on first open, to keep them out of the initial JS (the 150 KB budget).
const HelpSheet = defineAsyncComponent(() => import("./HelpSheet.vue"));
const ShortcutDialog = defineAsyncComponent(() => import("./ShortcutDialog.vue"));

const NO_MIDDLE = "This screen has two panes, so there is no middle pane to focus.";

const root = ref<HTMLElement | null>(null);
const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const shell = useShellStore();
const connection = useConnectionStore();
const agent = useAgentStore();
const showPane = useShowPane();
const help = useHelp();
const searchKeys = useSearchKeys();
const stepping = useStepping();
const helpLoaded = ref(false);
const shortcutsLoaded = ref(false);
watchEffect(() => {
  if (help.slug.value !== null) helpLoaded.value = true;
  if (shell.shortcutsOpen) shortcutsLoaded.value = true;
});

const screen = computed(() => screenOf(route.meta));
// Synchronously, so the screen's panes and the Agent's host are laid out for it in the same render.
watch(screen, (next) => layout.setScreen(next), { immediate: true, flush: "sync" });

// After the DOM update, so the new screen or tier has rendered the host before the pane moves into it:
// the host is a child's, which renders after this shell's own update. The element, not its id: a pane group
// rebuilt for a yielded rail or an inner pane makes a new host under the same id, and the pane must follow it.
const agentHost = ref<HTMLElement | string | null>(null);
watch(
  () => (route.matched.length ? [`#${hostId(screen.value, layout.tier, "agent")}`, layout.yielded, layout.inner] : null),
  (target) => (agentHost.value = target && (document.querySelector<HTMLElement>(target[0] as string) ?? (target[0] as string))),
  { flush: "post", immediate: true },
);

useShellWidth(root, (width) => layout.setWidth(width));
// On <html> as well, so a sheet portalled to <body> gets the narrow tier's 44px targets.
watchEffect(() => (document.documentElement.dataset.tier = layout.tier));
// The drawer leaves with its tier, and the menu belongs to the narrow one.
watch(
  () => layout.tier,
  () => shell.$patch({ corpusDrawerOpen: false, outlineCorpusOpen: false, menuOpen: false }),
);

function paneFor(action: Action): string | null | undefined {
  const screenSpec = SCREENS[screen.value];
  // Below 900px the shortcuts choose the screen's own tab, as on every other step.
  const spec = layout.inner && layout.tier !== "narrow" ? screenSpec.inner! : screenSpec;
  if (action === "focus-corpus") return spec.first;
  if (action === "focus-paper") return spec.middle;
  return action === "focus-agent" ? "agent" : undefined;
}

useShortcuts((action, event) => {
  const pane = paneFor(action);
  if (pane === null) {
    shell.said = "";
    void nextTick(() => (shell.said = NO_MIDDLE));
    return true;
  }
  if (pane !== undefined) {
    void showPane(pane);
    return true;
  }
  if (action === "escape") return searchKeys.escape();
  if (action === "search") return searchKeys.find();
  if (action === "step") return stepping(event.shiftKey ? -1 : 1);
  if (action === "help") {
    shell.shortcutsOpen = false;
    void help.show();
    return true;
  }
  if (action === "shortcuts") {
    if (help.slug.value !== null) void help.hide();
    shell.shortcutsOpen = true;
    return true;
  }
  return passageKey(action, document.activeElement) || agentKey(action, agent, document.activeElement);
});

// A new screen's heading takes focus, so a screen reader starts there; a way back from R1 lands on the grid.
const stopFocus = router.afterEach((to, from) => {
  if (to.name === "explorer") shell.explorerPath = to.fullPath;
  if (to.name === "paper" && from.name !== "paper") shell.readerFrom = from.name === "explorer" ? (from.query as Record<string, string>) : null;
  if (from.name === undefined || to.name === from.name) return;
  const back = from.name === "paper" && to.name === "explorer";
  // Without a scroll of its own: the grid's restored offset is the way back's.
  void nextTick(() => ((back && document.querySelector<HTMLElement>("[data-results-grid]")) || document.querySelector<HTMLElement>("[data-screen-heading]"))?.focus({ preventScroll: true }));
});
// Back from R1 lands on the entry before it, whose selection is the paper first opened: it lands on the last one
// instead, before the explorer draws, so the restored scroll is measured against it.
const stopSelect = router.beforeEach((to, from) => {
  if (from.name !== "paper" || to.name !== "explorer") return true;
  const state = parseQuery(to.query);
  const citekey = String(from.params.citekey);
  if (state.sel === citekey || rowsKey(state) !== rowsKey(parseQuery(from.query))) return true;
  return { name: "explorer", query: toQuery({ ...state, sel: citekey }), replace: true };
});

onMounted(() => {
  void connection.loadStatus();
  void agent.attach();
});
onBeforeUnmount(() => {
  stopFocus();
  stopSelect();
  agent.detach();
});
</script>

<template>
  <div ref="root" class="bg-background flex h-dvh flex-col overflow-hidden" :data-tier="layout.tier" :data-screen="screen">
    <a
      href="#agent-pane"
      class="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:p-2"
      @click.prevent="showPane('agent')"
    >Skip to the Agent pane</a>
    <TopBar />
    <!-- Outside the panes, so it is heard while the Agent pane is a background tab. -->
    <p aria-live="polite" class="sr-only">{{ agent.waiting ? "The agent is waiting for you." : "" }}</p>
    <p aria-live="polite" data-ask-said class="sr-only">{{ shell.said }}</p>
    <main class="min-h-0 flex-1">
      <RouterView />
    </main>
    <!-- Below 900px the tabs draw it, above themselves. -->
    <StatusBar v-if="layout.tier !== 'narrow'" />
    <HelpSheet v-if="helpLoaded" />
    <ShortcutDialog v-if="shortcutsLoaded" />
    <!-- Rendered once and moved between the screens' hosts, so the conversation is never remounted. -->
    <Teleport v-if="agentHost" defer :to="agentHost">
      <AgentPane />
    </Teleport>
  </div>
</template>
