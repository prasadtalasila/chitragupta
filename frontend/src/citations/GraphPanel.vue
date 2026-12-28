<script setup lang="ts">
import { computed, defineAsyncComponent } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { corpusView } from "@/corpus/views";

import CitationsLegend from "./CitationsLegend.vue";
import { COUNT, declares, placeable, YEAR } from "./elements";

// Its own chunk: cytoscape loads when a graph is first drawn, never with the table.
const CitationsCanvas = defineAsyncComponent(() => import("./CitationsCanvas.vue"));

const props = defineProps<{ network: CitationsNetwork }>();
const emit = defineEmits<{ clear: [] }>();
const route = useRoute();
const router = useRouter();
const around = computed(() => props.network.around!);
const names = computed(() => around.value.chosen.map((id) => props.network.papers.find((paper) => paper.id === id)!.name).join(" and "));

interface Message {
  heading: string;
  text: string;
  act: "table" | "clear";
}

const message = computed<Message | null>(() => {
  const { fields } = props.network;
  const lacking = [declares(fields, YEAR) ? "" : "years", declares(fields, COUNT) ? "" : "citation counts"].filter(Boolean).join(" or ");
  if (lacking) return { heading: `This network has no ${lacking}`, text: "The graph places papers by year and by citations, so it cannot be drawn. The table lists the same papers.", act: "table" };
  const { chosen, links, total } = around.value;
  if (chosen.every((id) => links[id] === 0)) {
    const [has, it] = chosen.length === 1 ? ["has", "it"] : ["have", "them"];
    return { heading: `${names.value} ${has} no links in this network`, text: `No paper here cites ${it}, or is cited by ${it}. The reference list may be missing from OpenAlex.`, act: "table" };
  }
  if (total === chosen.length && !props.network.edges.length) return { heading: "No paper around your choice matches these filters", text: "Change or clear the filters to see the papers linked to your choice.", act: "clear" };
  if (!placeable(props.network).dated.length) return { heading: "None of these papers has a year", text: "The graph places papers by year, so it cannot be drawn. The table lists the same papers.", act: "table" };
  return null;
});

function act(): void {
  if (message.value!.act === "clear") emit("clear");
  else void router.push({ path: corpusView("citations-table").path, query: route.query });
}
</script>

<template>
  <section v-if="message" data-graph-message aria-labelledby="citations-message" class="flex flex-col items-center gap-3 pt-12 text-center">
    <h3 id="citations-message" class="max-w-lg text-base font-semibold break-words">{{ message.heading }}</h3>
    <p class="text-muted-foreground max-w-md text-sm">{{ message.text }}</p>
    <Button variant="outline" size="sm" @click="act">{{ message.act === "clear" ? "Clear filters" : "See it in the table" }}</Button>
  </section>
  <template v-else>
    <CitationsCanvas class="min-h-64 flex-1" :network="network" />
    <CitationsLegend :network="network" />
  </template>
</template>
