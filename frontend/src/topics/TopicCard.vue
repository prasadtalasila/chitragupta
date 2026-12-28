<script setup lang="ts">
import { computed } from "vue";

import type { FamilyBrokerage } from "@/api/generated/corpus/discover";
import { Button } from "@/components/ui/button";
import PopupActions from "@/panes/PopupActions.vue";
import { useTopicsStore } from "@/stores/topics";

import { keywordsOf } from "./keywords";
import { linkedTopics } from "./linked";
import PapersTable from "./PapersTable.vue";
import { FAMILIES, type Family } from "./query";

const READING: Readonly<Record<string, string>> = {
  none: "no neighbours in this family",
  single: "one neighbour",
  theme: "reads as a theme: its neighbours mostly connect",
  bridge: "reads as a bridge: its neighbours mostly do not connect",
};
const FAMILY_TITLES: Readonly<Record<Family, string>> = { overlap: "Shares papers", semantic: "Semantically near" };

const props = defineProps<{ label: string; graph?: boolean }>();
const topics = useTopicsStore();
const topic = computed(() => topics.whole.value!.topics.find((one) => one.label === props.label)!);
const pinned = computed(() => topics.settings.pins.includes(props.label));
const shown = computed(() => new Set([...topics.graph.value!.topics.map((one) => one.label), ...topics.settings.pins]));
const linked = computed(() => linkedTopics(topic.value.linked, topics.settings.families).filter((one) => shown.value.has(one.label)));
const counted = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;

function figure(value: number | null): string {
  return value === null ? "—" : value.toFixed(2);
}

function stats(family: Family): FamilyBrokerage {
  return topic.value.analysis![family];
}

// The graph then shows what was asked for, which the popup would cover.
function toggle(): void {
  topics.togglePin(props.label);
  topics.closeDetail();
}
</script>

<template>
  <section data-topic-card class="flex flex-col gap-3">
    <p class="text-muted-foreground text-xs">{{ topic.origin }} · {{ counted(topic.members.length, "paper") }} · {{ counted(linked.length, "linked topic") }}</p>
    <p v-if="keywordsOf(topic)" data-keywords class="text-muted-foreground text-xs">Keywords: {{ keywordsOf(topic) }}</p>
    <PopupActions :label="label" :sections="[]" :open="null" prefix="topic">
      <template v-if="graph" #before><Button size="sm" variant="outline" @click="toggle">{{ pinned ? "Remove from graph" : "Add to graph" }}</Button></template>
    </PopupActions>
    <PapersTable :papers="topic.members" :caption="`Papers of ${label}`" />
    <section v-if="linked.length" aria-labelledby="topic-linked" data-linked>
      <h3 id="topic-linked" class="text-sm font-semibold">Linked topics</h3>
      <ul class="mt-1 flex flex-col gap-1 text-sm">
        <li v-for="one in linked" :key="one.label" class="flex items-baseline gap-2">
          <button type="button" class="min-w-0 flex-1 py-0.5 text-start underline underline-offset-4" @click="topics.select(one.label)">{{ one.label }}</button>
          <button type="button" class="text-muted-foreground shrink-0 py-0.5 text-xs underline underline-offset-4" :aria-label="`${one.shared === null ? 'Closest papers' : 'Papers in both'}: ${label} and ${one.label}`" @click="topics.chooseLink(label, one.label)">{{ one.shared === null ? "semantically near" : `${one.shared} in both` }}</button>
        </li>
      </ul>
    </section>
    <section v-if="topic.analysis" aria-labelledby="topic-brokerage">
      <h3 id="topic-brokerage" class="text-xs font-semibold">Theme or bridge?</h3>
      <dl v-for="family in FAMILIES" :key="family" class="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-xs" :data-brokerage="family">
        <dt class="col-span-2 font-medium">{{ FAMILY_TITLES[family] }}: {{ READING[topic.roles![family]] }}</dt>
        <dt class="text-muted-foreground">degree</dt><dd>{{ stats(family).degree }}</dd>
        <dt class="text-muted-foreground">ego density</dt><dd>{{ figure(stats(family).ego_density) }}</dd>
        <dt class="text-muted-foreground">effective size</dt><dd>{{ figure(stats(family).effective_size) }}</dd>
        <dt class="text-muted-foreground">constraint</dt><dd>{{ figure(stats(family).constraint) }}</dd>
      </dl>
      <p class="text-muted-foreground mt-1 text-xs">Stored by the topic-graph stage, corpus-wide whatever the filters.</p>
    </section>
  </section>
</template>
