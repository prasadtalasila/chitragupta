<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { parseQuery, toQuery } from "@/explorer/query";
import { usePaperStore } from "@/stores/paper";

export interface Crumb {
  label: string;
  to?: RouteLocationRaw;
}

const props = defineProps<{ trail?: readonly Crumb[] }>();
const route = useRoute();
const paper = usePaperStore();

const SCREEN_CRUMBS: Readonly<Record<string, readonly Crumb[]>> = {
  landing: [{ label: "Home" }],
  explorer: [{ label: "Corpus" }],
};

// R1's: "Corpus ▸ “query” ▸ title", the first two linking to the explorer URL its query names.
function readerCrumbs(): Crumb[] {
  const citekey = String(route.params.citekey);
  const state = parseQuery(route.query);
  const back = { name: "explorer", query: toQuery({ ...state, sel: citekey }) };
  const title = paper.entries[citekey]?.payload?.title ?? citekey;
  const query = state.q.trim() ? [{ label: `“${state.q.trim()}”`, to: back }] : [];
  return [{ label: "Corpus", to: back }, ...query, { label: title }];
}

const crumbs = computed(() => props.trail ?? (route.name === "paper" ? readerCrumbs() : SCREEN_CRUMBS[String(route.name)] ?? []));
</script>

<template>
  <nav v-if="crumbs.length" aria-label="Breadcrumb" class="min-w-0 text-sm">
    <ol class="flex min-w-0 items-center gap-1">
      <li v-for="(crumb, index) in crumbs" :key="index" class="flex min-w-0 items-center gap-1">
        <span v-if="index" aria-hidden="true" class="text-muted-foreground">▸</span>
        <RouterLink v-if="crumb.to && index < crumbs.length - 1" :to="crumb.to" class="truncate underline-offset-2 hover:underline">{{ crumb.label }}</RouterLink>
        <span v-else class="truncate" :aria-current="index === crumbs.length - 1 ? 'page' : undefined">{{ crumb.label }}</span>
      </li>
    </ol>
  </nav>
</template>
