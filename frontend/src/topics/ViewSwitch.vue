<script setup lang="ts">
import { Network, Table2 } from "lucide-vue-next";
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";

const route = useRoute();
const router = useRouter();
const graphView = computed(() => route.meta.view === "graph");

// The route changes and the query goes with it; the store is never touched here.
function show(graph: boolean): void {
  if (graph !== graphView.value) void router.push({ path: graph ? "/topics/graph" : "/topics", query: route.query });
}
</script>

<template>
  <div role="group" aria-label="View" data-view-switch class="flex shrink-0 rounded-md border p-0.5">
    <Button size="sm" :variant="graphView ? 'ghost' : 'secondary'" :aria-pressed="!graphView" data-view="table" @click="show(false)"><Table2 aria-hidden="true" />Table</Button>
    <Button size="sm" :variant="graphView ? 'secondary' : 'ghost'" :aria-pressed="graphView" data-view="graph" @click="show(true)"><Network aria-hidden="true" />Graph</Button>
  </div>
</template>
