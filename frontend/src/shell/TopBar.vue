<script setup lang="ts">
import { CircleQuestionMark, Menu } from "lucide-vue-next";
import { defineAsyncComponent, ref } from "vue";
import { RouterLink } from "vue-router";

import { useHelp } from "@/composables/useHelp";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import BreadcrumbNav from "./BreadcrumbNav.vue";
import ConnectionIndicator from "./ConnectionIndicator.vue";
import IconButton from "./IconButton.vue";
import SearchBox from "./SearchBox.vue";
import ThemeToggle from "./ThemeToggle.vue";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const MenuSheet = defineAsyncComponent(() => import("./MenuSheet.vue"));
// Loaded once the bar is drawn: its menu would add about 18 KB to the initial JS.
const DraftSelector = defineAsyncComponent(() => import("./DraftSelector.vue"));

const connection = useConnectionStore();
const layout = useLayoutStore();
const shell = useShellStore();
const menuLoaded = ref(false);
const help = useHelp();

function openMenu(): void {
  menuLoaded.value = true;
  shell.menuOpen = true;
}
</script>

<template>
  <header class="relative flex h-12 shrink-0 items-center gap-2 border-b px-3">
    <RouterLink to="/" aria-label="chitragupta, Home" class="inline-flex items-center justify-center rounded-md font-semibold underline-offset-2 hover:underline">chitragupta</RouterLink>
    <span class="min-w-0 truncate text-sm">{{ connection.project }}</span>
    <span v-if="layout.tier !== 'narrow'" class="text-muted-foreground text-xs">{{ connection.version }}</span>
    <BreadcrumbNav v-if="layout.tier !== 'narrow'" />
    <div class="flex min-w-0 flex-1" :class="layout.tier === 'narrow' ? 'justify-end' : 'justify-center'">
      <SearchBox />
    </div>
    <div class="flex items-center gap-2">
      <DraftSelector v-if="layout.tier !== 'narrow'" />
      <ConnectionIndicator />
      <ThemeToggle v-if="layout.tier !== 'narrow'" />
      <IconButton label="Help" @click="help.show()">
        <CircleQuestionMark aria-hidden="true" />
      </IconButton>
      <IconButton v-if="layout.tier === 'narrow'" label="Menu" @click="openMenu">
        <Menu aria-hidden="true" />
      </IconButton>
    </div>
    <MenuSheet v-if="menuLoaded" />
  </header>
</template>
