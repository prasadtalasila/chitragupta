<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import type { FamilyBrokerage } from "@/api/generated/corpus/discover";
import PopupActions from "@/panes/PopupActions.vue";
import { type Section, useTopicsStore } from "@/stores/topics";

import { linksBy } from "./linked";
import LookAround from "./LookAround.vue";
import { FAMILIES, type Family } from "./query";
import TopicPapers from "./TopicPapers.vue";

const SECTIONS: readonly { id: Section; name: string }[] = [
  { id: "papers", name: "Show papers" },
  { id: "around", name: "Look around" },
];
const READING: Readonly<Record<string, string>> = {
  none: "no neighbours in this family",
  single: "one neighbour",
  theme: "reads as a theme: its neighbours mostly connect",
  bridge: "reads as a bridge: its neighbours mostly do not connect",
};
const FAMILY_TITLES: Readonly<Record<Family, string>> = { overlap: "Shares papers", semantic: "Semantically near" };

const topics = useTopicsStore();
const view = computed(() => topics.topic.value!);
const roles = computed(() => topics.graph.value!.topics.find((one) => one.label === view.value.topic.label)?.roles);
const pinned = computed(() => topics.settings.pins.includes(view.value.topic.label));
const links = computed(() => linksBy(view.value.linked, topics.settings.families).size);
const opened = computed(() => topics.settings.open.includes(view.value.topic.label));

function figure(value: number | null): string {
  return value === null ? "—" : value.toFixed(2);
}

function stats(family: Family): FamilyBrokerage {
  return view.value.brokerage![family];
}
</script>

<template>
  <section data-topic-card class="flex flex-col gap-3">
    <p class="text-muted-foreground text-xs">{{ view.topic.provenance }} · {{ view.topic.size }} paper{{ view.topic.size === 1 ? "" : "s" }} · {{ links }} linked topic{{ links === 1 ? "" : "s" }}</p>
    <PopupActions :label="view.topic.label" :sections="SECTIONS" :open="topics.section" prefix="topic" @change="topics.section = $event as Section | null" />
    <TopicPapers v-if="topics.section === 'papers'" />
    <LookAround v-else-if="topics.section === 'around'" />
    <p v-if="view.topic.terms.length" data-terms class="text-muted-foreground text-xs">{{ view.topic.terms.slice(0, 5).join(", ") }}</p>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" variant="outline" :aria-pressed="pinned" @click="topics.togglePin(view.topic.label)">{{ pinned ? "Unpin" : "Pin" }}</Button>
      <Button size="sm" variant="outline" :aria-pressed="opened" data-open-papers @click="topics.toggleOpen(view.topic.label)">{{ opened ? "Close papers on the graph" : "Open papers as nodes" }}</Button>
    </div>
    <p v-if="view.note" class="text-muted-foreground text-xs">{{ view.note }}</p>
    <section v-if="view.brokerage" aria-labelledby="topic-brokerage">
      <h3 id="topic-brokerage" class="text-xs font-semibold">Theme or bridge?</h3>
      <dl v-for="family in FAMILIES" :key="family" class="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-xs" :data-brokerage="family">
        <dt class="col-span-2 font-medium">{{ FAMILY_TITLES[family] }}<template v-if="roles">: {{ READING[roles[family]] }}</template></dt>
        <dt class="text-muted-foreground">degree</dt><dd>{{ stats(family).degree }}</dd>
        <dt class="text-muted-foreground">ego density</dt><dd>{{ figure(stats(family).ego_density) }}</dd>
        <dt class="text-muted-foreground">effective size</dt><dd>{{ figure(stats(family).effective_size) }}</dd>
        <dt class="text-muted-foreground">constraint</dt><dd>{{ figure(stats(family).constraint) }}</dd>
      </dl>
      <p class="text-muted-foreground mt-1 text-xs">Stored by the topic-graph stage, corpus-wide whatever the filters.</p>
    </section>
  </section>
</template>
