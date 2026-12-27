<script setup lang="ts">
import { computed } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { OFFLINE } from "@/stores/console";
import { useTopicsStore } from "@/stores/topics";

import { linksBy } from "./linked";

const STEPS = [
  { reach: "1", name: "1 step" },
  { reach: "2", name: "2 steps" },
] as const;

const topics = useTopicsStore();
const links = computed(() => linksBy(topics.topic.value!.linked, topics.settings.families));
const ring = (hop: number) => topics.around.value?.rings.find((one) => one.hop === hop)?.topics ?? [];
const near = computed(() => ring(1));
const far = computed(() => ring(2));
</script>

<template>
  <section id="topic-around" aria-label="Topics around this one" class="flex flex-col gap-2 text-sm">
    <div role="group" aria-label="How far to look" class="flex gap-2">
      <ToggleButton v-for="step in STEPS" :key="step.reach" :pressed="topics.reach === step.reach" @click="topics.reach = step.reach">{{ step.name }}</ToggleButton>
    </div>
    <template v-if="topics.around.value">
      <ul v-if="near.length" class="flex flex-col gap-1">
        <li v-for="topic in near" :key="topic.label">
          <button type="button" class="py-0.5 text-start underline underline-offset-4" @click="topics.select(topic.label)">{{ topic.label }}</button>
          <span class="text-muted-foreground ms-2 text-xs">{{ links.get(topic.label)?.join(" · ") }}</span>
        </li>
      </ul>
      <p v-else role="status">No topic is linked to this one.</p>
    </template>
    <p v-if="topics.around.state === 'loading'" role="status">Looking around…</p>
    <div v-else-if="topics.around.state !== 'ready'" class="flex flex-col items-start gap-2">
      <p role="status">{{ topics.around.problem ?? OFFLINE }}</p>
      <Button size="sm" variant="outline" @click="topics.around.retry()">Try again</Button>
    </div>
    <template v-else-if="topics.reach === '2' && near.length">
      <template v-if="far.length">
        <h3 class="text-xs font-semibold">2 steps away</h3>
        <ul class="flex flex-col gap-1">
          <li v-for="topic in far" :key="topic.label"><button type="button" class="py-0.5 text-start underline underline-offset-4" @click="topics.select(topic.label)">{{ topic.label }}</button></li>
        </ul>
      </template>
      <p v-else role="status">No topic is 2 steps away.</p>
    </template>
  </section>
</template>
