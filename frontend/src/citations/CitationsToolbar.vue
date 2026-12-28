<script setup lang="ts">
import { X } from "lucide-vue-next";
import { computed, ref } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import HowMany from "@/graph/HowMany.vue";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";

import { useDelayed } from "./delayed";
import DirectionPickers from "./DirectionPickers.vue";
import { placeable } from "./elements";
import FilterChips from "./FilterChips.vue";
import { filteredBy, MAX_TEXT } from "./filters";
import MoreFilters from "./MoreFilters.vue";
import PresetButtons from "./PresetButtons.vue";

// `clearable`: false where the view itself draws Clear filters.
const props = defineProps<{ network: CitationsNetwork; clearable: boolean }>();
const citations = useCitationsStore();
const layout = useLayoutStore();
const more = ref<InstanceType<typeof MoreFilters> | null>(null);
const narrow = computed(() => layout.tier === "narrow");
const filtered = computed(() => filteredBy(citations.settings.filters, props.network.fields));

const text = ref("");
const { later, flush } = useDelayed({
  draft: () => [text.value.trim()],
  held: () => [citations.settings.find],
  send: ([find]) => (citations.settings.find = find!),
  reset: () => (text.value = citations.settings.find),
});

function typed(event: Event): void {
  text.value = (event.target as HTMLInputElement).value;
  later();
}

const answer = computed(() => (citations.drawing ? citations.graph : citations.shown));
const drawn = computed(() => (citations.drawing ? citations.graph.value : null));
const counts = computed(() => {
  const found = answer.value.value;
  return found && !citations.drawing ? `${found.papers.length} of ${found.around?.linked ?? found.total} papers` : "";
});
const undated = computed(() => {
  const left = drawn.value ? placeable(drawn.value).undated.length : 0;
  return left ? `${left} left out: no year, and no dated paper beside ${left === 1 ? "it" : "them"}` : "";
});
const hidden = computed(() => {
  const found = answer.value.value;
  if (!found?.hidden_unknown_total) return "";
  const names = found.hidden_unknown.map(({ name, count }) => ({ label: found.fields.find((field) => field.name === name)?.label ?? name, count }));
  const said = names.length === 1 ? `${names[0]!.label} unknown` : names.map(({ label, count }) => `${label} unknown (${count})`).join(", ");
  return `${found.hidden_unknown_total} hidden: ${said}`;
});

function clear(): void {
  citations.clearFilters();
  more.value!.focus();
}

defineExpose({ clear });
</script>

<template>
  <div data-citations-toolbar class="relative mb-2 flex shrink-0 flex-wrap items-center gap-2">
    <DirectionPickers v-if="!narrow && network.around" />
    <input
      v-if="!citations.drawing"
      type="search"
      aria-label="Filter papers…"
      placeholder="Filter papers…"
      autocomplete="off"
      :maxlength="MAX_TEXT"
      :value="text"
      :class="['border-input bg-background h-8 rounded-md border px-2 text-sm', narrow ? 'w-full' : 'w-48']"
      @input="typed"
      @keydown.enter.prevent="flush"
      @blur="flush"
    >
    <MoreFilters ref="more" :network="network" :filtered="filtered" />
    <ToggleButton v-if="citations.drawing" :pressed="citations.settings.names" @click="citations.settings.names = !citations.settings.names">Names</ToggleButton>
    <PresetButtons v-if="!narrow && !citations.drawing" :presets="network.presets" />
    <div class="flex basis-full flex-wrap items-center gap-2 text-xs">
      <HowMany v-if="drawn" :shown="drawn.papers.length" :total="drawn.around!.total" :value="citations.settings.many" noun="papers" @set="citations.setMany" />
      <p role="status" class="empty:-me-2" :aria-busy="answer.state === 'loading'">{{ counts }}<template v-if="hidden">{{ " " }}<span class="text-muted-foreground">{{ hidden }}</span></template><template v-if="undated">{{ " " }}<span data-undated class="text-muted-foreground">{{ undated }}</span></template></p>
      <!-- The graph has no box for words to find, so the ones the table brought are named here. -->
      <Button v-if="citations.drawing && citations.settings.find" variant="secondary" size="xs" data-found @click="citations.dropFind()">Words: {{ citations.settings.find }}<X aria-hidden="true" /><span class="sr-only">Remove</span></Button>
      <FilterChips :filtered="filtered" @last="more!.focus()" />
      <Button v-if="clearable && (filtered.length || citations.settings.find || citations.narrowed)" variant="link" size="xs" class="underline" @click="clear">Clear filters</Button>
    </div>
  </div>
</template>
