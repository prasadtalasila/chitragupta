<script setup lang="ts">
import { type Component, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch, watchEffect } from "vue";
import { useRoute, useRouter } from "vue-router";

import { agentKey } from "@/agent/keys";
import { useHelp } from "@/composables/useHelp";
import { useShellWidth } from "@/composables/useShellWidth";
import { useShortcuts } from "@/composables/useShortcuts";
import type { Action } from "@/keys/shortcuts";
import type { Tier } from "@/layout/tiers";
import AgentPane from "@/panes/AgentPane.vue";
import CorpusPane from "@/panes/CorpusPane.vue";
import PaperPane from "@/panes/PaperPane.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import MediumLayout from "./MediumLayout.vue";
import NarrowLayout from "./NarrowLayout.vue";
import { focusPane, hostId, isTextEntry, type Pane, PANES } from "./panes";
import TopBar from "./TopBar.vue";
import WideLayout from "./WideLayout.vue";

// Loaded on first open, to keep them out of the initial JS (the 150 KB budget).
const HelpSheet = defineAsyncComponent(() => import("./HelpSheet.vue"));
const ShortcutDialog = defineAsyncComponent(() => import("./ShortcutDialog.vue"));

const LAYOUTS: Readonly<Record<Tier, Component>> = { wide: WideLayout, medium: MediumLayout, narrow: NarrowLayout };
const PANE_VIEWS: Readonly<Record<Pane, Component>> = { corpus: CorpusPane, paper: PaperPane, agent: AgentPane };
const PANE_OF: Readonly<Partial<Record<Action, Pane>>> = {
  "focus-corpus": "corpus",
  "focus-paper": "paper",
  "focus-agent": "agent",
};

const root = ref<HTMLElement | null>(null);
const layout = useLayoutStore();
const shell = useShellStore();
const connection = useConnectionStore();
const agent = useAgentStore();
const route = useRoute();
const router = useRouter();
const help = useHelp();
const helpLoaded = ref(false);
const shortcutsLoaded = ref(false);
watchEffect(() => {
  if (help.slug.value !== null) helpLoaded.value = true;
  if (shell.shortcutsOpen) shortcutsLoaded.value = true;
});

useShellWidth(root, (width) => layout.setWidth(width));
// On <html> as well, so a sheet portalled to <body> gets the narrow tier's 44px targets.
watchEffect(() => (document.documentElement.dataset.tier = layout.tier));
// The drawer leaves with its tier, and the menu belongs to the narrow one.
watch(
  () => layout.tier,
  () => shell.$patch({ corpusDrawerOpen: false, menuOpen: false }),
);

async function showPane(pane: Pane): Promise<void> {
  if (layout.tier === "narrow") await router.replace({ query: { ...route.query, pane } });
  else if (pane === "corpus" && layout.tier === "medium") shell.corpusDrawerOpen = true;
  else if (pane !== "paper") layout.setCollapsed(pane, false);
  // A frame, not a tick: Reka shows a tab or a sheet some ticks after its state changes.
  await new Promise((done) => requestAnimationFrame(done));
  focusPane(pane);
}

// Esc belongs to an open sheet, which closes itself; otherwise it leaves a text box for its pane.
function leaveTextBox(): boolean {
  const active = document.activeElement;
  if (shell.anyOpen || help.slug.value !== null || !isTextEntry(active)) return false;
  active.closest<HTMLElement>("[data-pane]")?.focus();
  return true;
}

useShortcuts((action) => {
  const pane = PANE_OF[action];
  if (pane !== undefined) {
    void showPane(pane);
    return true;
  }
  if (action === "escape") return leaveTextBox();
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
  return agentKey(action, agent, document.activeElement);
});

onMounted(() => {
  void connection.loadStatus();
  void agent.attach();
});
onBeforeUnmount(() => agent.detach());
</script>

<template>
  <div ref="root" class="bg-background flex h-dvh flex-col overflow-hidden" :data-tier="layout.tier">
    <a
      href="#agent-pane"
      class="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:p-2"
      @click.prevent="showPane('agent')"
    >Skip to the Agent pane</a>
    <TopBar />
    <!-- Outside the panes, so it is heard while the Agent pane is a background tab. -->
    <p aria-live="polite" class="sr-only">{{ agent.waiting ? "The agent is waiting for you." : "" }}</p>
    <main class="min-h-0 flex-1">
      <component :is="LAYOUTS[layout.tier]" />
    </main>
    <HelpSheet v-if="helpLoaded" />
    <ShortcutDialog v-if="shortcutsLoaded" />
    <Teleport v-for="pane in PANES" :key="pane" defer :to="`#${hostId(layout.tier, pane)}`">
      <component :is="PANE_VIEWS[pane]" />
    </Teleport>
  </div>
</template>
