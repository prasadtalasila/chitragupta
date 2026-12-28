<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useTopicsStore } from "@/stores/topics";

import ChoiceList, { type Choice } from "./ChoiceList.vue";
import { chipsOf } from "./filters";
import { SWATCH } from "./origins";
import { type Family, type Hops, HOPS, type Origin } from "./query";

const STEPS: Readonly<Record<Hops, string>> = { "1": "1 step", "2": "2 steps", all: "All" };
const ORIGIN_CHOICES: readonly Choice<Origin>[] = [
  { value: "seed", title: "seed", hint: "you wrote it in content/seed_topics.toml", mark: `size-2 rounded-full ${SWATCH.seed}` },
  { value: "keyword", title: "keyword", hint: "the extractor proposed it into content/keywords.toml", mark: `size-2 rounded-full ${SWATCH.keyword}` },
  { value: "corroborated", title: "corroborated", hint: "both files name it", mark: `size-2 rounded-full ${SWATCH.corroborated}` },
  { value: "emergent", title: "emergent", hint: "the topic model found it alone", mark: `size-2 rounded-full ${SWATCH.emergent}` },
];
const FAMILY_CHOICES: readonly Choice<Family>[] = [
  { value: "overlap", title: "shares papers", hint: "more papers in both than chance would give", mark: "border-muted-foreground w-4 border-t" },
  { value: "semantic", title: "semantically near", hint: "the topics are close in meaning", mark: "border-muted-foreground w-4 border-t border-dashed" },
];

const topics = useTopicsStore();
const trigger = ref<InstanceType<typeof Button> | null>(null);
const set = computed(() => chipsOf(topics.settings).length);

function papers(event: Event): void {
  const input = event.target as HTMLInputElement;
  topics.setPapers(input.valueAsNumber);
  // The same number again changes nothing the box would follow.
  input.value = String(topics.settings.papers);
}

defineExpose({ focus: () => (trigger.value!.$el as HTMLElement).focus() });
</script>

<template>
  <Popover>
    <PopoverTrigger as-child>
      <Button ref="trigger" variant="outline" size="sm" data-filters>Filters{{ set ? ` · ${set}` : "" }}<ChevronDown aria-hidden="true" /></Button>
    </PopoverTrigger>
    <PopoverContent align="start" :collision-padding="8" aria-label="Filters" class="flex max-h-(--reka-popover-content-available-height) w-80 max-w-[calc(100vw-1rem)] flex-col gap-4 overflow-y-auto p-4">
      <fieldset v-if="topics.settings.pins.length">
        <legend class="mb-1 text-sm font-semibold">Steps</legend>
        <div class="flex flex-wrap gap-2">
          <ToggleButton v-for="hops in HOPS" :key="hops" :data-steps="hops" :pressed="topics.settings.hops === hops" @click="topics.settings.hops = hops">{{ STEPS[hops] }}</ToggleButton>
        </div>
        <p class="text-muted-foreground mt-1 text-xs">How many links away from the topics you chose.</p>
      </fieldset>
      <ChoiceList name="Topics" :items="ORIGIN_CHOICES" :chosen="topics.settings.origins" :set="topics.setOrigin" />
      <ChoiceList name="Links" :items="FAMILY_CHOICES" :chosen="topics.settings.families" :set="topics.setFamily" />
      <label class="flex items-center gap-2 text-sm">
        <span class="font-semibold">Papers</span> at least
        <input type="number" min="1" step="1" aria-label="Papers at least" :value="topics.settings.papers" class="border-input bg-background h-8 w-16 rounded-md border px-2 text-sm" @change="papers">
      </label>
      <p v-if="topics.settings.pins.length" class="text-muted-foreground text-xs">The topics you chose always stay.</p>
    </PopoverContent>
  </Popover>
</template>
