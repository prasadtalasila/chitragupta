<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw } from "vue-router";

import type { DiscoverCompare, DiscoverHops, DiscoverPaper, DiscoverPath, DiscoverPayload, DiscoverSearch, DiscoverTopic, DiscoverWhy } from "@/api/generated/corpus/discover";
import { Button } from "@/components/ui/button";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import PathAnswer from "@/topics/PathAnswer.vue";
import WhyAnswer from "@/topics/WhyAnswer.vue";

import PaperItems from "./PaperItems.vue";
import { type AskState, FOUND, minPapersOf, originsOf, toAskQuery } from "./query";
import SaveOverview from "./SaveOverview.vue";

// `labels`: the topics the filter from Topics leaves in.
const props = defineProps<{ answer: DiscoverPayload; state: AskState; labels: ReadonlySet<string> }>();
const emit = defineEmits<{ more: [] }>();
const ledger = useLedgerTitlesStore();

function as<T extends DiscoverPayload>(view: T["view"]): T | null {
  return props.answer.view === view ? (props.answer as T) : null;
}

const topic = computed(() => as<DiscoverTopic>("topic"));
const search = computed(() => as<DiscoverSearch>("search"));
const paper = computed(() => as<DiscoverPaper>("paper"));
const around = computed(() => as<DiscoverHops>("hops"));
const compare = computed(() => as<DiscoverCompare>("compare"));
const path = computed(() => as<DiscoverPath>("path"));
// The one view left: no question asks for the others.
const why = computed(() => props.answer as DiscoverWhy);
const shared = computed(() => compare.value!.pairs[0]!.shared);
const readAs = computed(() => (topic.value !== null && topic.value.topic.label.toLowerCase() !== props.state.about.toLowerCase() ? topic.value.topic.label : null));

const counted = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;
const outside = (label: string) => !props.labels.has(label);

function asking(change: Partial<AskState>): RouteLocationRaw {
  return { path: "/corpus/discover", query: toAskQuery({ question: "subject", about: "", paper: "", a: "", b: "", hops: "1", by: "overlap", k: FOUND, origins: props.state.origins, papers: props.state.papers, ...change }) };
}

const graph = computed<RouteLocationRaw | null>(() => {
  const { a, b, hops, by } = props.state;
  const own: Readonly<Partial<Record<DiscoverPayload["view"], Record<string, string | string[]>>>> = {
    topic: { sel: topic.value?.topic.label ?? "", show: "node" },
    hops: { pin: a, hops },
    compare: { pin: [a, b] },
    path: { pin: [a, b], ask: `path-${by}` },
    why: { pin: [a, b], ask: "why" },
  };
  const query = own[props.answer.view];
  const [origins, papers] = [originsOf(props.state), minPapersOf(props.state)];
  return query ? { path: "/corpus/topics/graph", query: { ...query, ...(origins && { origins }), ...(papers && { papers }) } } : null;
});
</script>

<template>
  <template v-if="topic">
    <h2 class="text-base font-semibold">{{ topic.topic.label }} has {{ counted(topic.members.length, "paper") }}</h2>
    <p v-if="readAs" data-read-as class="text-muted-foreground">“{{ state.about }}” was read as the topic {{ readAs }}.</p>
    <p v-if="topic.note" class="text-muted-foreground text-xs">{{ topic.note }}</p>
    <PaperItems :papers="topic.members" />
  </template>
  <template v-else-if="search">
    <h2 class="text-base font-semibold">No topic matches “{{ search.query }}”. A search of your papers found:</h2>
    <p v-if="search.note" class="text-muted-foreground text-xs">{{ search.note }}</p>
    <PaperItems :papers="search.results" />
    <Button v-if="search.results.length >= state.k" variant="outline" size="sm" class="self-start" @click="emit('more')">Show more</Button>
  </template>
  <template v-else-if="paper">
    <h2 class="text-base font-semibold">{{ ledger.titles[paper.citekey] ?? paper.citekey }} is in {{ counted(paper.topics.length, "topic") }}</h2>
    <ul class="flex flex-col gap-1">
      <li v-for="one in paper.topics" :key="one.label"><RouterLink :to="asking({ about: one.label })" class="underline underline-offset-4">{{ one.label }}</RouterLink></li>
    </ul>
  </template>
  <template v-else-if="around">
    <h2 class="text-base font-semibold">Around {{ around.topic }}</h2>
    <p v-if="!around.rings.length">No topic is linked to this one.</p>
    <section v-for="ring in around.rings" :key="ring.hop">
      <h3 class="text-xs font-semibold">{{ counted(ring.hop, "step") }} away</h3>
      <ul class="mt-1 flex flex-col gap-1">
        <li v-for="one in ring.topics" :key="one.label"><RouterLink :to="asking({ question: 'around', a: one.label, hops: state.hops })" class="underline underline-offset-4">{{ one.label }}</RouterLink></li>
      </ul>
    </section>
    <p v-if="around.rings.length && around.unreached" class="text-muted-foreground text-xs">{{ counted(around.unreached, "topic") }} {{ around.unreached === 1 ? "is" : "are" }} further away or not linked.</p>
  </template>
  <template v-else-if="compare">
    <h2 class="text-base font-semibold">{{ state.a }} and {{ state.b }} share {{ shared.length ? counted(shared.length, "paper") : "no paper" }}</h2>
    <PaperItems :papers="shared.map((citekey) => ({ citekey }))" />
  </template>
  <PathAnswer v-else-if="path" :answer="path" :between="[state.a, state.b]" :outside="outside" />
  <WhyAnswer v-else :answer="why" />
  <div v-if="graph" class="flex flex-wrap items-center gap-2">
    <Button as-child variant="outline" size="sm"><RouterLink :to="graph" data-in-graph>Show in the graph</RouterLink></Button>
    <SaveOverview v-if="topic" :key="topic.topic.label" :label="topic.topic.label" :origins="originsOf(state)" :min-papers="state.papers" />
  </div>
</template>
