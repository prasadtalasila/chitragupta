<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { parseQuery, toQuery } from "@/explorer/query";
import { genreLabel } from "@/landing/genres";
import { usePaperStore } from "@/stores/paper";
import { useBookStore } from "@/stores/book";
import { useStepsStore } from "@/stores/steps";

export interface Crumb {
  label: string;
  to?: RouteLocationRaw;
}

const props = defineProps<{ trail?: readonly Crumb[] }>();
const route = useRoute();
const paper = usePaperStore();
const steps = useStepsStore();
const books = useBookStore();

const SCREEN_CRUMBS: Readonly<Record<string, readonly Crumb[]>> = {
  landing: [{ label: "Home" }],
  explorer: [{ label: "Home", to: "/" }, { label: "Corpus" }],
  topics: [{ label: "Home", to: "/" }, { label: "Topics" }],
  "topics-graph": [{ label: "Home", to: "/" }, { label: "Topics" }],
};

// R1's: "Home ▸ Corpus ▸ “query” ▸ title", Corpus and the query linking to the explorer URL its query names.
function readerCrumbs(): Crumb[] {
  const citekey = String(route.params.citekey);
  const state = parseQuery(route.query);
  const back = { name: "explorer", query: toQuery({ ...state, sel: citekey }) };
  const title = paper.entries[citekey]?.payload?.title ?? citekey;
  const query = state.q.trim() ? [{ label: `“${state.q.trim()}”`, to: back }] : [];
  return [{ label: "Home", to: "/" }, { label: "Corpus", to: back }, ...query, { label: title }];
}

// The draft's: "Home ▸ genre ▸ title", both as the core read them; the path until its steps load.
function draftCrumbs(): Crumb[] {
  const draft = String(route.params.draft);
  const entry = steps.drafts[draft]?.entry;
  if (!entry) return [{ label: "Home", to: "/" }, { label: draft }];
  return [{ label: "Home", to: "/" }, { label: genreLabel(entry.genre) }, { label: entry.title ?? draft }];
}

// The book's: "Home ▸ title · Book", the title the core read from its outline.
function bookCrumbs(): Crumb[] {
  const book = String(route.params.book);
  return [{ label: "Home", to: "/" }, { label: `${books.books[book]?.pipeline?.title ?? book} · Book` }];
}

// "Home ▸ Commands ▸ leaf", the leaf as the route names it, until a view is chosen.
function commandsCrumbs(): Crumb[] {
  const leaf = String(route.params.leaf ?? "");
  if (!leaf) return [{ label: "Home", to: "/" }, { label: "Commands" }];
  return [{ label: "Home", to: "/" }, { label: "Commands", to: "/commands" }, { label: leaf.split("/").join(" ") }];
}

const BUILT: Readonly<Record<string, () => Crumb[]>> = { paper: readerCrumbs, draft: draftCrumbs, book: bookCrumbs, commands: commandsCrumbs };

const crumbs = computed(() => props.trail ?? BUILT[String(route.name)]?.() ?? SCREEN_CRUMBS[String(route.name)] ?? []);
</script>

<template>
  <nav v-if="crumbs.length" aria-label="Breadcrumb" class="min-w-0 text-sm">
    <ol class="flex min-w-0 items-center gap-1">
      <li v-for="(crumb, index) in crumbs" :key="index" class="flex min-w-0 items-center gap-1">
        <span v-if="index" aria-hidden="true" class="text-muted-foreground">▸</span>
        <RouterLink v-if="crumb.to && index < crumbs.length - 1" :to="crumb.to" class="text-muted-foreground truncate rounded-sm underline-offset-2 hover:underline">{{ crumb.label }}</RouterLink>
        <span v-else-if="index < crumbs.length - 1" class="text-muted-foreground truncate">{{ crumb.label }}</span>
        <span v-else class="truncate font-medium" aria-current="page">{{ crumb.label }}</span>
      </li>
    </ol>
  </nav>
</template>
