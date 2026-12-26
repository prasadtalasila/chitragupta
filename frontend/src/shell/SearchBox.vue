<script setup lang="ts">
import { Search, X } from "lucide-vue-next";
import { computed, nextTick, ref } from "vue";
import { type RouteLocationRaw, useRouter } from "vue-router";

import { platformOf } from "@/keys/shortcuts";
import BoxSwitch from "@/search/BoxSwitch.vue";
import QuickFind from "@/search/QuickFind.vue";
import { cameFrom, leaveSearch, SEARCH_BOX } from "@/search/focus";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { type Choice, optionId, useQuickStore } from "@/stores/quick";
import { useShellStore } from "@/stores/shell";

import IconButton from "./IconButton.vue";

const quick = useQuickStore();
const router = useRouter();
const layout = useLayoutStore();
const shell = useShellStore();
const connection = useConnectionStore();
const mac = platformOf(navigator) === "mac";
const box = ref<HTMLInputElement | null>(null);
const narrow = computed(() => layout.tier === "narrow");
const shown = computed(() => !narrow.value || shell.searchOpen || quick.text !== "");
const hinted = computed(() => layout.roomyBar && quick.text === "");
const offline = computed(() => connection.link === "offline");
const asks = computed(() => (quick.mode === "query" ? "Query your papers" : "Find a paper"));

async function expand(): Promise<void> {
  shell.searchOpen = true;
  await nextTick();
  box.value?.focus();
}

function folded(event: FocusEvent): void {
  const inside = (event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null);
  if (inside) return;
  quick.close();
  if (!quick.text) shell.searchOpen = false;
}

function close(): void {
  quick.clear();
  shell.searchOpen = false;
  leaveSearch();
}

// A citekey or a title opens the paper on its own, with the whole ledger as its list; an author lists theirs.
function targetOf(choice: Choice): RouteLocationRaw {
  if ("citekey" in choice) return { name: "paper", params: { citekey: choice.citekey } };
  if (choice.kind === "author") return { name: "search", query: { author: choice.name } };
  if (choice.kind === "all") return { name: "search", query: { q: choice.text } };
  if (choice.kind === "query") return { name: "query", query: { q: choice.text.split(/\s+/).join(" ") } };
  return { name: "query", query: { saved: choice.id } };
}

// The box goes back to Find once a query is sent, so the next Ctrl+K finds a paper.
function choose(choice: Choice): void {
  quick.close();
  if (choice.kind === "query" || choice.kind === "saved") {
    quick.clear();
    quick.become("find");
  }
  void router.push(targetOf(choice));
}

const ARROWS: Readonly<Record<string, 1 | -1>> = { ArrowDown: 1, ArrowUp: -1 };

// The arrows move through the popup; Enter chooses its active option, or with none shows all in Find. Tab is never
// bound: it leaves the box.
function onKey(event: KeyboardEvent): void {
  if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey) return;
  const by = ARROWS[event.key];
  if (by !== undefined && quick.choices.length) {
    event.preventDefault();
    quick.move(by);
    return;
  }
  const text = quick.text.trim();
  if (event.key !== "Enter" || !text) return;
  event.preventDefault();
  const active = quick.open && quick.active !== null ? quick.choices[quick.active] : undefined;
  choose(active ?? { kind: quick.mode === "query" ? "query" : "all", text, label: text });
}
</script>

<template>
  <IconButton v-if="!shown" label="Search" @click="expand">
    <Search aria-hidden="true" />
  </IconButton>
  <div
    v-else
    role="search"
    class="flex min-w-0 items-center gap-2"
    :class="narrow ? 'bg-background absolute inset-0 z-10 px-3' : 'w-full max-w-md'"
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
        :aria-label="`${asks}, from anywhere`"
        :placeholder="asks"
        maxlength="512"
        :aria-keyshortcuts="mac ? 'Meta+K' : 'Control+K'"
        :aria-describedby="offline ? 'search-offline' : undefined"
        :value="quick.text"
        class="border-input bg-background h-8 w-full rounded-md border px-2 text-sm"
        :class="narrow ? 'pe-32' : hinted ? 'pe-40' : 'pe-28'"
        @input="quick.type(($event.target as HTMLInputElement).value)"
        @focus="cameFrom($event.relatedTarget)"
        @keydown="onKey"
      >
      <div class="pointer-events-none absolute inset-y-0 right-1 flex items-center gap-2">
        <kbd v-if="hinted" aria-hidden="true" class="text-muted-foreground font-mono text-xs">{{ mac ? "⌘ K" : "Ctrl K" }}</kbd>
        <BoxSwitch />
      </div>
      <QuickFind @choose="choose" />
    </div>
    <span v-if="offline" id="search-offline" :class="layout.roomyBar ? 'text-muted-foreground shrink-0 text-xs' : 'sr-only'">Search needs the server</span>
    <IconButton v-if="narrow" label="Close search" @click="close">
      <X aria-hidden="true" />
    </IconButton>
  </div>
</template>
