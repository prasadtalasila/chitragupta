<script setup lang="ts">
import { computed, ref } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";

import { useDelayed } from "./delayed";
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

const counts = computed(() => (citations.shown.value ? `${citations.shown.value.papers.length} of ${citations.shown.value.total} papers` : ""));
const hidden = computed(() => {
  const found = citations.shown.value;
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
  <div data-citations-toolbar class="mb-2 flex shrink-0 flex-wrap items-center gap-2">
    <input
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
    <PresetButtons v-if="!narrow" :presets="network.presets" />
    <div class="flex basis-full flex-wrap items-center gap-2 text-xs">
      <p role="status" class="empty:-me-2" :aria-busy="citations.shown.state === 'loading'">{{ counts }}<template v-if="hidden">{{ " " }}<span class="text-muted-foreground">{{ hidden }}</span></template></p>
      <FilterChips :filtered="filtered" @last="more!.focus()" />
      <Button v-if="clearable && (filtered.length || citations.settings.find)" variant="link" size="xs" class="underline" @click="clear">Clear filters</Button>
    </div>
  </div>
</template>
