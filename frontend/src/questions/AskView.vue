<script setup lang="ts">
import { computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverPayload } from "@/api/generated/corpus/discover";
import { OFFLINE } from "@/api/problems";
import { discover, getTopicGraph } from "@/api/topics";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper } from "@/panes/usePopupPaper";
import { logged } from "@/stores/console";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import { loaded } from "@/stores/loaded";
import { type Family, type Hops, ORIGINS } from "@/topics/query";

import AskAnswer from "./AskAnswer.vue";
import PickField from "./PickField.vue";
import { askOf, type AskState, FOUND, isPair, lacks, minPapersOf, originsOf, parseAsk, type Question, QUESTIONS, toAskQuery, topicsOf } from "./query";

const REACHES: readonly { hops: Hops; title: string }[] = [
  { hops: "1", title: "1 step" },
  { hops: "2", title: "2 steps" },
  { hops: "all", title: "Everything linked" },
];
const LINKS: readonly { by: Family; title: string }[] = [
  { by: "overlap", title: "Shared papers" },
  { by: "semantic", title: "Meaning" },
];

const route = useRoute();
const router = useRouter();
const ledger = useLedgerTitlesStore();
const { reading, back } = usePopupPaper();

// The address is the one state of the page.
const state = computed(() => parseAsk(route.query));
const graph = loaded<TopicGraph>(() => {
  const [origins, minPapers] = [originsOf(state.value), minPapersOf(state.value)];
  return { key: JSON.stringify([origins, minPapers]), run: () => getTopicGraph(origins, minPapers) };
});
const ready = computed(() => graph.value !== null);
const labels = computed(() => new Set(graph.value?.topics.map((topic) => topic.label)));
const hidden = computed(() => ORIGINS.filter((origin) => !state.value.origins.includes(origin)));
// What the filters set on Topics leave out here too.
const left = computed(() => [
  ...(hidden.value.length ? [`${hidden.value.join(", ")} topics are left out.`] : []),
  ...(state.value.papers > 1 ? [`Topics of fewer than ${state.value.papers} papers are left out.`] : []),
]);
// The core reads a name it lacks as the nearest topic, which for these questions would answer about another one.
const absent = computed(() => {
  const name = topicsOf(state.value).find((topic) => !labels.value.has(topic));
  if (name === undefined) return null;
  return left.value.length ? `“${name}” is not among the topics shown: the filter from Topics may leave it out.` : `“${name}” is not a topic.`;
});
const missing = computed(() => lacks(state.value) ?? absent.value);
const answer = loaded<DiscoverPayload>(() => {
  if (!ready.value || missing.value !== null) return null;
  const ask = askOf(state.value);
  return { key: JSON.stringify(ask), run: () => logged("corpus discover", discover(ask), { open: false }) };
});

const topics = computed(() => [...labels.value].map((value) => ({ value })));
const papers = computed(() => Object.entries(ledger.titles).map(([value, title]) => ({ value, title })));

function set(change: Partial<AskState>): void {
  void router.replace({ path: route.path, query: toAskQuery({ ...state.value, ...change }) });
}

function asked(event: Event): void {
  set({ question: (event.target as HTMLSelectElement).value as Question });
}

onMounted(() => void ledger.load());
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <div v-if="!ready" class="flex flex-col items-start gap-2">
      <p role="status" class="whitespace-pre-line">{{ graph.state === "loading" ? "Loading the topics…" : (graph.problem ?? OFFLINE) }}</p>
      <Button v-if="graph.state !== 'loading'" variant="outline" size="sm" @click="graph.retry()">Try again</Button>
    </div>
    <DetailPopup v-else :open="reading !== null" :label="reading ?? ''" choice="" :reading="reading" @close="back" @back="back">
      <div class="flex flex-col gap-3">
        <div class="flex flex-col gap-1">
          <label for="ask-question" class="text-muted-foreground text-xs">What do you want to know?</label>
          <select id="ask-question" :value="state.question" class="border-input bg-background h-11 w-full min-w-0 rounded-md border px-3 text-sm" @change="asked">
            <option v-for="question in QUESTIONS" :key="question.id" :value="question.id">{{ question.title }}</option>
          </select>
        </div>
        <div data-ask-fields class="flex flex-wrap gap-3">
          <PickField v-if="state.question === 'subject'" key="about" name="about" label="Subject" noun="topic" placeholder="A topic or any phrase" free :value="state.about" :items="topics" @choose="set({ about: $event, k: FOUND })" />
          <PickField v-else-if="state.question === 'paper'" key="paper" name="paper" label="Paper" noun="paper" placeholder="A citekey or a title" :value="state.paper" :items="papers" @choose="set({ paper: $event })" />
          <template v-else>
            <PickField key="a" name="a" label="Topic" noun="topic" placeholder="Type or choose a topic" :value="state.a" :items="topics" @choose="set({ a: $event })" />
            <PickField v-if="isPair(state.question)" key="b" name="b" label="And topic" noun="topic" placeholder="Type or choose a topic" :value="state.b" :items="topics" @choose="set({ b: $event })" />
          </template>
        </div>
        <div v-if="state.question === 'around'" role="group" aria-label="How far to look" class="flex flex-wrap gap-2">
          <ToggleButton v-for="reach in REACHES" :key="reach.hops" :pressed="state.hops === reach.hops" @click="set({ hops: reach.hops })">{{ reach.title }}</ToggleButton>
        </div>
        <div v-if="state.question === 'connect'" role="group" aria-label="Linked by" class="flex flex-wrap items-center gap-2">
          <span class="text-muted-foreground text-xs">Linked by</span>
          <ToggleButton v-for="link in LINKS" :key="link.by" :pressed="state.by === link.by" @click="set({ by: link.by })">{{ link.title }}</ToggleButton>
        </div>
        <div v-if="left.length" data-topics-filter class="bg-muted flex flex-wrap items-center gap-2 rounded-md p-3 text-xs">
          <p>A filter from Topics is on. {{ left.join(" ") }}</p>
          <Button variant="outline" size="sm" @click="set({ origins: [...ORIGINS], papers: 1 })">Show all topics</Button>
        </div>
        <section data-answer aria-label="Answer" aria-live="polite" class="flex flex-col gap-3 rounded-md border p-4 text-sm">
          <p v-if="missing !== null" class="text-muted-foreground">{{ missing }}</p>
          <p v-else-if="answer.state === 'loading'">Looking…</p>
          <AskAnswer v-else-if="answer.value" :answer="answer.value" :state="state" :labels="labels" @more="set({ k: state.k + FOUND })" />
          <template v-else>
            <p class="whitespace-pre-line">{{ answer.problem ?? OFFLINE }}</p>
            <Button variant="outline" size="sm" class="self-start" @click="answer.retry()">Try again</Button>
          </template>
        </section>
      </div>
      <template #paper><PopupPaper :citekey="reading!" :details="false" @back="back" /></template>
    </DetailPopup>
  </div>
</template>
