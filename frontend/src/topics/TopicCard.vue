<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import type { FamilyBrokerage } from "@/api/generated/corpus/discover";
import { useTopicsStore } from "@/stores/topics";
import { paperLink } from "@/usage/links";

import EntryText from "./EntryText.vue";
import { FAMILIES, type Family } from "./query";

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
const opened = computed(() => topics.settings.open.includes(view.value.topic.label));

function figure(value: number | null): string {
  return value === null ? "—" : value.toFixed(2);
}

function stats(family: Family): FamilyBrokerage {
  return view.value.brokerage![family];
}
</script>

<template>
  <section aria-labelledby="topic-card" data-topic-card class="flex flex-col gap-3">
    <div class="flex items-start gap-2">
      <h3 id="topic-card" class="flex-1 font-semibold">{{ view.topic.label }}</h3>
      <Button size="sm" variant="outline" :aria-pressed="pinned" @click="topics.togglePin(view.topic.label)">{{ pinned ? "Unpin" : "Pin" }}</Button>
    </div>
    <p class="text-muted-foreground text-xs">{{ view.topic.provenance }} · {{ view.topic.size }} papers<template v-if="view.topic.terms.length"> · {{ view.topic.terms.slice(0, 5).join(", ") }}</template></p>
    <p v-if="view.note" class="text-muted-foreground text-xs">{{ view.note }}</p>
    <section v-if="view.brokerage" aria-labelledby="topic-brokerage">
      <h4 id="topic-brokerage" class="text-xs font-semibold">Theme or bridge?</h4>
      <dl v-for="family in FAMILIES" :key="family" class="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-xs" :data-brokerage="family">
        <dt class="col-span-2 font-medium">{{ FAMILY_TITLES[family] }}<template v-if="roles">: {{ READING[roles[family]] }}</template></dt>
        <dt class="text-muted-foreground">degree</dt><dd>{{ stats(family).degree }}</dd>
        <dt class="text-muted-foreground">ego density</dt><dd>{{ figure(stats(family).ego_density) }}</dd>
        <dt class="text-muted-foreground">effective size</dt><dd>{{ figure(stats(family).effective_size) }}</dd>
        <dt class="text-muted-foreground">constraint</dt><dd>{{ figure(stats(family).constraint) }}</dd>
      </dl>
      <p class="text-muted-foreground mt-1 text-xs">Stored by the topic-graph stage, corpus-wide whatever the filters.</p>
    </section>
    <section aria-labelledby="topic-papers">
      <div class="flex items-center gap-2">
        <h4 id="topic-papers" class="flex-1 text-xs font-semibold">Papers · {{ view.members.length }}</h4>
        <Button size="sm" variant="outline" :aria-pressed="opened" data-open-papers @click="topics.toggleOpen(view.topic.label)">{{ opened ? "Close papers on the graph" : "Open papers as nodes" }}</Button>
      </div>
      <ul class="mt-1 flex flex-col gap-2">
        <li v-for="member in view.members" :key="member.citekey" class="text-xs">
          <RouterLink :to="paperLink(member.citekey)" class="font-mono underline underline-offset-4">{{ member.citekey }}</RouterLink>
          <EntryText class="text-muted-foreground" :entry="member.entry" />
        </li>
      </ul>
    </section>
    <section aria-labelledby="topic-linked">
      <h4 id="topic-linked" class="text-xs font-semibold">Linked topics</h4>
      <ul class="mt-1 flex flex-col gap-1 text-xs">
        <li v-for="link in view.linked.overlap" :key="`o:${link.label}`">
          <button type="button" class="underline-offset-4 hover:underline" @click="topics.select(link.label)">{{ link.label }}</button>
          <span class="text-muted-foreground"> · shares {{ link.shared.length }} paper{{ link.shared.length === 1 ? "" : "s" }} (Jaccard {{ link.jaccard.toFixed(2) }})</span>
        </li>
        <li v-for="link in view.linked.semantic" :key="`s:${link.label}`">
          <button type="button" class="underline-offset-4 hover:underline" @click="topics.select(link.label)">{{ link.label }}</button>
          <span class="text-muted-foreground"> · semantically near ({{ link.similarity.toFixed(2) }})</span>
        </li>
        <li v-if="!view.linked.overlap.length && !view.linked.semantic.length" class="text-muted-foreground">None in either family.</li>
      </ul>
    </section>
  </section>
</template>
