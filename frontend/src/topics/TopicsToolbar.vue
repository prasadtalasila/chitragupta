<script setup lang="ts">
import { X } from "lucide-vue-next";
import { computed, nextTick, ref } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import HowMany from "@/graph/HowMany.vue";
import { OPEN_ALL_MOST, useTopicsStore } from "@/stores/topics";

import { chipsOf, type FilterName, without } from "./filters";
import GroupsPicker from "./GroupsPicker.vue";
import TopicFilters from "./TopicFilters.vue";
import TopicSearch from "./TopicSearch.vue";

const props = defineProps<{ graph: boolean }>();

const topics = useTopicsStore();
const filters = ref<InstanceType<typeof TopicFilters> | null>(null);
const row = ref<HTMLElement | null>(null);
const uncovered = computed(() => topics.graph.value!.uncovered.length);
const count = computed(() => topics.graph.value!.topics.length);
const chips = computed(() => chipsOf(topics.settings));
const grouped = computed(() => props.graph && topics.settings.grouped);
const drawn = computed(() => (props.graph ? topics.around.value : null));
const tooMany = computed(() => count.value > OPEN_ALL_MOST);
const listed = computed(() => {
  if (props.graph && topics.settings.pins.length) return "";
  const near = props.graph ? null : topics.near.value;
  return `${near ? near.total : count.value} of ${topics.whole.value!.topics.length} topics`;
});

async function drop(name: FilterName, index: number): Promise<void> {
  Object.assign(topics.settings, without(name));
  await nextTick();
  const next = row.value!.querySelectorAll<HTMLElement>("[data-chip] button")[index];
  if (next) next.focus();
  else filters.value!.focus();
}

function clear(): void {
  topics.clearFilters();
  filters.value!.focus();
}
</script>

<template>
  <div data-topic-toolbar class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
    <TopicSearch v-if="!graph" :suggest="false" />
    <TopicFilters ref="filters" />
    <template v-if="grouped">
      <ToggleButton pressed @click="topics.settings.grouped = false">Groups shown</ToggleButton>
      <GroupsPicker />
      <Button variant="outline" size="sm" :disabled="tooMany" :aria-describedby="tooMany ? 'topics-open-all' : undefined" @click="topics.openAll()">Open all</Button>
      <Button variant="outline" size="sm" :disabled="!topics.settings.opened.length" @click="topics.closeAll()">Close all</Button>
      <p v-if="tooMany" id="topics-open-all" class="text-muted-foreground text-xs">Open all works up to {{ OPEN_ALL_MOST }} topics; this graph has {{ count }}.</p>
    </template>
    <GroupsPicker v-if="!graph" />
    <ToggleButton v-if="graph" :pressed="topics.settings.names" @click="topics.settings.names = !topics.settings.names">Names</ToggleButton>
    <ToggleButton v-if="uncovered" class="ms-auto" :pressed="topics.settings.answer === 'uncovered'" data-ask="uncovered" @click="topics.ask('uncovered')">Uncovered · {{ uncovered }}</ToggleButton>
    <div ref="row" class="flex basis-full flex-wrap items-center gap-2 text-xs">
      <HowMany v-if="drawn" :shown="drawn.topics.length" :total="drawn.total" :all="drawn.corpus" :value="topics.settings.many" noun="topics" @set="topics.setMany" />
      <p v-else-if="listed" role="status">{{ listed }}</p>
      <ul v-if="chips.length" class="contents">
        <li v-for="(chip, index) in chips" :key="chip.name" data-chip class="bg-muted flex max-w-full items-center gap-1 rounded-full ps-3 pe-1">
          <span class="truncate">{{ chip.text }}</span>
          <button type="button" class="hover:bg-background flex size-6 shrink-0 items-center justify-center rounded-full" :aria-label="`Remove ${chip.label}`" @click="drop(chip.name, index)"><X aria-hidden="true" class="size-3" /></button>
        </li>
      </ul>
      <Button v-if="chips.length" variant="link" size="xs" class="underline" @click="clear">Clear filters</Button>
    </div>
  </div>
</template>
