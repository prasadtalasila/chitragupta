<script setup lang="ts">
import { Search, X } from "lucide-vue-next";
import { computed, nextTick, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { useStepping } from "@/composables/useStepping";
import { platformOf } from "@/keys/shortcuts";
import CorpusButton from "@/search/CorpusButton.vue";
import QuickFind from "@/search/QuickFind.vue";
import { cameFrom, leaveSearch, SEARCH_BOX } from "@/search/focus";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { type Choice, optionId, useQuickStore } from "@/stores/quick";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

import IconButton from "./IconButton.vue";

const search = useSearchStore();
const quick = useQuickStore();
const router = useRouter();
const layout = useLayoutStore();
const shell = useShellStore();
const connection = useConnectionStore();
const mac = platformOf(navigator) === "mac";
const box = ref<HTMLInputElement | null>(null);
const stepping = useStepping();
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
  if (inside) return;
  quick.close();
  if (!search.active) shell.searchOpen = false;
}

function close(): void {
  search.clear();
  quick.clear();
  shell.searchOpen = false;
  leaveSearch(search.stepPane);
}

function typed(value: string): void {
  search.type(value);
  quick.type(value);
}

// A citekey or a title opens the paper on its own, with the whole ledger as its list; an author lists theirs.
function choose(choice: Choice): void {
  quick.close();
  if (choice.kind === "author") void router.push({ name: "search", query: { author: choice.name } });
  else void router.push({ name: "paper", params: { citekey: choice.citekey } });
}

const ARROWS: Readonly<Record<string, 1 | -1>> = { ArrowDown: 1, ArrowUp: -1 };

// The arrows move through the popup; Enter chooses its active option, and with none Enter and Shift+Enter step
// through the step pane's matches, keeping focus here for the next one. Tab is never bound: it leaves the box.
function onKey(event: KeyboardEvent): void {
  if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey) return;
  const by = ARROWS[event.key];
  if (by !== undefined && quick.choices.length) {
    event.preventDefault();
    quick.move(by);
    return;
  }
  if (event.key !== "Enter") return;
  if (quick.open && quick.active !== null) {
    event.preventDefault();
    choose(quick.choices[quick.active]!);
    return;
  }
  if (stepping(event.shiftKey ? -1 : 1)) event.preventDefault();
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
        role="combobox"
        aria-autocomplete="list"
        aria-controls="quick-find"
        :aria-expanded="quick.open && quick.choices.length > 0"
        :aria-activedescendant="quick.open && quick.active !== null ? optionId(quick.active) : undefined"
        aria-label="Search the corpus"
        placeholder="Search"
        :aria-keyshortcuts="mac ? 'Meta+K' : 'Control+K'"
        :aria-busy="search.busy || undefined"
        :aria-describedby="offline ? 'search-offline' : undefined"
        :value="search.query"
        class="border-input bg-background h-8 w-full rounded-md border px-2 text-sm"
        :class="{ 'pe-36': layout.tier === 'wide', 'pe-24': layout.tier === 'medium' }"
        @input="typed(($event.target as HTMLInputElement).value)"
        @focus="cameFrom($event.relatedTarget)"
        @keydown="onKey"
      >
      <div class="pointer-events-none absolute inset-y-0 right-1 flex items-center gap-2">
        <kbd v-if="!narrow && !search.query" aria-hidden="true" class="text-muted-foreground font-mono text-xs">{{ mac ? "⌘ K" : "Ctrl K" }}</kbd>
        <CorpusButton v-if="!narrow" :query="search.query" :compact="layout.tier !== 'wide'" />
      </div>
      <QuickFind @choose="choose" />
    </div>
    <p aria-live="polite" data-search-said class="sr-only">{{ search.said }}</p>
    <span v-if="offline" id="search-offline" class="text-muted-foreground shrink-0 text-xs">Search needs the server</span>
    <CorpusButton v-if="narrow" :query="search.query" compact />
    <IconButton v-if="narrow" label="Close search" @click="close">
      <X aria-hidden="true" />
    </IconButton>
  </div>
</template>
