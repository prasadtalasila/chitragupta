<script setup lang="ts">
import { Search, X } from "lucide-vue-next";
import { computed, nextTick, ref, watch } from "vue";

import { platformOf } from "@/keys/shortcuts";
import { cameFrom, leaveSearch, SEARCH_BOX } from "@/search/focus";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

import IconButton from "./IconButton.vue";

const search = useSearchStore();
const layout = useLayoutStore();
const shell = useShellStore();
const connection = useConnectionStore();
const mac = platformOf(navigator) === "mac";
const box = ref<HTMLInputElement | null>(null);
const narrow = computed(() => layout.tier === "narrow");
const shown = computed(() => !narrow.value || shell.searchOpen || search.active);
const offline = computed(() => search.state === "offline" || connection.link === "offline");

async function expand(): Promise<void> {
  shell.searchOpen = true;
  await nextTick();
  box.value?.focus();
}

function folded(event: FocusEvent): void {
  const inside = (event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null);
  if (!inside && !search.active) shell.searchOpen = false;
}

function close(): void {
  search.clear();
  shell.searchOpen = false;
  leaveSearch();
}

// No timer of its own: a search the server did not answer is sent again when it answers.
watch(
  () => connection.link,
  (link) => {
    if (link === "connected" && search.state === "offline") search.retry();
  },
);
</script>

<template>
  <IconButton v-if="!shown" label="Search" @click="expand">
    <Search aria-hidden="true" />
  </IconButton>
  <div
    v-else
    role="search"
    class="flex min-w-0 items-center gap-2"
    :class="narrow ? 'bg-background absolute inset-0 z-10 px-3' : 'w-full max-w-sm'"
    @focusout="folded"
  >
    <div class="relative min-w-0 flex-1">
      <input
        ref="box"
        v-bind="{ [SEARCH_BOX]: '' }"
        type="search"
        aria-label="Search the corpus"
        placeholder="Search"
        :aria-keyshortcuts="mac ? 'Meta+K' : 'Control+K'"
        :aria-busy="search.busy || undefined"
        :aria-describedby="offline ? 'search-offline' : undefined"
        :value="search.query"
        class="border-input bg-background h-8 w-full rounded-md border px-2 text-sm"
        @input="search.type(($event.target as HTMLInputElement).value)"
        @focus="cameFrom($event.relatedTarget)"
      >
      <kbd
        v-if="!narrow && !search.query"
        aria-hidden="true"
        class="text-muted-foreground pointer-events-none absolute inset-y-0 right-2 flex items-center font-mono text-xs"
      >{{ mac ? "⌘ K" : "Ctrl K" }}</kbd>
    </div>
    <span v-if="offline" id="search-offline" class="text-muted-foreground shrink-0 text-xs">Search needs the server</span>
    <IconButton v-if="narrow" label="Close search" @click="close">
      <X aria-hidden="true" />
    </IconButton>
  </div>
</template>
