<script setup lang="ts">
import { CircleQuestionMark, Menu } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref } from "vue";
import { RouterLink } from "vue-router";

import { useHelp } from "@/composables/useHelp";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import BreadcrumbNav from "./BreadcrumbNav.vue";
import ConnectionIndicator from "./ConnectionIndicator.vue";
import IconButton from "./IconButton.vue";
import PlaceSwitcher from "./PlaceSwitcher.vue";
import SearchBox from "./SearchBox.vue";
import ThemeToggle from "./ThemeToggle.vue";

// Loaded on first open, to keep it out of the initial JS (the 170 KB budget).
const MenuSheet = defineAsyncComponent(() => import("./MenuSheet.vue"));

const connection = useConnectionStore();
const layout = useLayoutStore();
const shell = useShellStore();
const menuLoaded = ref(false);
const help = useHelp();
const version = computed(() => (/^\d/.test(connection.version) ? `v${connection.version}` : connection.version));
const homeTitle = computed(() => ["Home", connection.project, version.value].filter(Boolean).join(" · "));
const searchSpace = computed(() => (layout.tier === "narrow" ? "ml-auto shrink-0" : ["flex-1 justify-center", layout.roomyBar ? "min-w-76" : "min-w-64"]));

function openMenu(): void {
  menuLoaded.value = true;
  shell.menuOpen = true;
}
</script>

<template>
  <header class="relative flex h-12 shrink-0 items-center border-b px-3" :class="layout.tier === 'narrow' ? 'gap-1' : 'gap-2'">
    <RouterLink v-if="layout.tier !== 'narrow'" to="/" aria-label="chitragupta, Home" :title="homeTitle" class="inline-flex shrink-0 items-center justify-center rounded-md font-semibold underline-offset-2 hover:underline">chitragupta</RouterLink>
    <span v-if="layout.roomyBar && connection.version" class="text-muted-foreground shrink-0 text-xs">{{ version }}</span>
    <PlaceSwitcher />
    <BreadcrumbNav v-if="layout.tier !== 'narrow'" />
    <div class="flex" :class="searchSpace">
      <SearchBox />
    </div>
    <div class="flex shrink-0 items-center" :class="layout.tier === 'narrow' ? 'gap-1' : 'gap-2'">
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
