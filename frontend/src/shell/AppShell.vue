<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch, watchEffect } from "vue";
import { RouterView, useRoute, useRouter } from "vue-router";

import { agentKey } from "@/agent/keys";
import { useHelp } from "@/composables/useHelp";
import { useSearchBar } from "@/composables/useSearchBar";
import { useSearchKeys } from "@/composables/useSearchKeys";
import { useShellWidth } from "@/composables/useShellWidth";
import { useShortcuts } from "@/composables/useShortcuts";
import { useShowPane } from "@/composables/useShowPane";
import { useStepping } from "@/composables/useStepping";
import { corpusView, entryOf } from "@/corpus/views";
import { parseQuery, rowsKey, toQuery } from "@/explorer/query";
import type { Action } from "@/keys/shortcuts";
import AgentPane from "@/panes/AgentPane.vue";
import { passageKey } from "@/paper/keys";
import { isSearchBox } from "@/search/focus";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { agentHost } from "./agentHost";
import { collapseKey } from "./collapse";
import { SCREENS, screenOf } from "./screens";
import StatusBar from "./StatusBar.vue";
import ToastNote from "./ToastNote.vue";
import TopBar from "./TopBar.vue";

// Loaded on first open, to keep them out of the initial JS (the 170 KB budget).
const HelpSheet = defineAsyncComponent(() => import("./HelpSheet.vue"));
const ShortcutDialog = defineAsyncComponent(() => import("./ShortcutDialog.vue"));
const ConfirmWrite = defineAsyncComponent(() => import("@/authored/ConfirmWrite.vue"));

const SKIP = "sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:p-2";
const NO_MIDDLE = "This screen has two panes, so there is no middle pane to focus.";

const root = ref<HTMLElement | null>(null);
const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const shell = useShellStore();
const confirm = useConfirmStore();
const connection = useConnectionStore();
const agent = useAgentStore();
const showPane = useShowPane();
const help = useHelp();
const searchBar = useSearchBar();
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
watch(
  screen,
  (next) => {
    layout.setScreen(next);
    shell.searchOpen = next === "landing";
  },
  { immediate: true, flush: "sync" },
);

useShellWidth(root, (width) => layout.setWidth(width));
// On <html> as well, so a sheet portalled to <body> gets the narrow tier's 44px targets.
watchEffect(() => (document.documentElement.dataset.tier = layout.tier));
// The drawer leaves with its tier, and the menu belongs to the narrow one. The search box is drawn elsewhere on the
// other side of 900px, so a caret in it is taken there; read before the render that removes it.
watch(
  () => layout.tier,
  (now, before) => {
    shell.$patch({ corpusDrawerOpen: false, menuOpen: false });
    if ([now, before].includes("narrow") && isSearchBox(document.activeElement)) void searchBar.show();
  },
);

// A card never waits unseen: while one waits, the Agent pane stays open on every screen.
watch(
  () => agent.waiting && layout.collapsed.agent,
  (hidden) => {
    if (hidden) layout.setCollapsed("agent", false);
  },
  { immediate: true },
);

function paneFor(action: Action): string | null | undefined {
  const spec = SCREENS[screen.value];
  if (action === "focus-corpus") return spec.first;
  if (action === "focus-paper") return spec.middle;
  return action === "focus-agent" ? "agent" : undefined;
}

async function skipToMain(): Promise<void> {
  await showPane(SCREENS[screen.value].flex);
  document.querySelector<HTMLElement>("[data-screen-heading]")?.focus();
}

function toggled(action: Action): boolean {
  if (action === "console") layout.setConsoleOpen(!layout.consoleShown);
  else if (action === "home") void router.push("/");
  else if (action === "toggle-side" || action === "toggle-agent") return collapseKey(action, layout, shell);
  else return false;
  return true;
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
  if (toggled(action)) return true;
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

// The two lists of papers, whose rows the reader's page keeps as its results.
function isList(name: unknown): name is string {
  return name === "search" || name === "ledger";
}

// A new screen's heading takes focus, so a screen reader starts there; a way back from R1 lands on the grid.
const stopFocus = router.afterEach((to, from) => {
  if (to.meta.screen === "corpus") shell.explorerPath = to.fullPath;
  if (to.name === "paper" && from.name !== "paper") {
    shell.readerFrom = isList(from.name) ? { name: from.name, query: from.query as Record<string, string> } : null;
    shell.readerFromQuery = from.name === "query";
  }
  if (from.name === undefined || to.name === from.name) return;
  // A move along the view bar keeps focus on the link that was pressed.
  if (to.meta.screen === "corpus" && from.meta.screen === "corpus" && entryOf(corpusView(to.meta.view)) === entryOf(corpusView(from.meta.view))) return;
  const back = from.name === "paper" && isList(to.name);
  // Without a scroll of its own: the grid's restored offset is the way back's.
  void nextTick(() => ((back && document.querySelector<HTMLElement>("[data-results-grid]")) || document.querySelector<HTMLElement>("[data-screen-heading]"))?.focus({ preventScroll: true }));
});
// Back from R1 lands on the entry before it, whose selection is the paper first opened: it lands on the last one
// instead, before the explorer draws, so the restored scroll is measured against it.
const stopSelect = router.beforeEach((to, from) => {
  if (from.name !== "paper" || !isList(to.name)) return true;
  const state = parseQuery(to.query);
  const citekey = String(from.params.citekey);
  if (state.sel === citekey || rowsKey(state) !== rowsKey(parseQuery(from.query))) return true;
  return { name: to.name, query: toQuery({ ...state, sel: citekey }), replace: true };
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
    <a href="#main" :class="SKIP" @click.prevent="skipToMain">Skip to the main content</a>
    <a href="#agent-pane" :class="SKIP" @click.prevent="showPane('agent')">Skip to the Agent pane</a>
    <TopBar />
    <!-- Outside the panes, so it is heard while the Agent pane is a background tab. -->
    <p aria-live="polite" class="sr-only">{{ agent.waiting ? "The agent is waiting for you." : "" }}</p>
    <p aria-live="polite" data-ask-said class="sr-only">{{ shell.said }}</p>
    <main id="main" class="min-h-0 flex-1">
      <RouterView />
    </main>
    <!-- Below 900px the tabs draw it, above themselves. -->
    <StatusBar v-if="layout.tier !== 'narrow'" />
    <HelpSheet v-if="helpLoaded" />
    <ShortcutDialog v-if="shortcutsLoaded" />
    <ConfirmWrite v-if="confirm.pending" />
    <ToastNote />
    <!-- Rendered once and moved between the screens' hosts, so the conversation is never remounted. -->
    <Teleport v-if="agentHost" :to="agentHost">
      <AgentPane />
    </Teleport>
  </div>
</template>
