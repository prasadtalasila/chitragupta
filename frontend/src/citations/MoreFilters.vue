<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { Popover, PopoverAnchor, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";

import BooleanFilter from "./BooleanFilter.vue";
import ChoiceFilter from "./ChoiceFilter.vue";
import DirectionPickers from "./DirectionPickers.vue";
import { COUNT, YEAR } from "./elements";
import type { Filtered } from "./filters";
import PresetButtons from "./PresetButtons.vue";
import RangeFilter from "./RangeFilter.vue";
import TextFilter from "./TextFilter.vue";

const CONTROLS = { choice: ChoiceFilter, range: RangeFilter, boolean: BooleanFilter, text: TextFilter };
const KINDS = ["choice", "range", "boolean", "text"] as const;
// The graph's own two, across and up.
const AXES = [YEAR, COUNT];

const props = defineProps<{ network: CitationsNetwork; filtered: readonly Filtered[] }>();
const citations = useCitationsStore();
const layout = useLayoutStore();
const trigger = ref<InstanceType<typeof Button> | null>(null);
const around = computed(() => props.network.around);
// The papers a filter acts on: those around the choice, which itself always stays.
const total = computed(() => (around.value ? around.value.linked - around.value.chosen.length : props.network.total));
const axes = computed(() => AXES.flatMap((name) => props.network.fields.filter((field) => field.name === name)));
const rest = computed(() => KINDS.flatMap((kind) => props.network.fields.filter((field) => field.kind === kind && !AXES.includes(field.name))));
const often = computed(() => rest.value.filter((field) => field.kind === "choice" && field.known * 2 >= total.value));
const first = computed(() => [...axes.value, ...often.value]);
const others = computed(() => rest.value.filter((field) => !often.value.includes(field)));
const narrow = computed(() => layout.tier === "narrow");
const values = computed(() => new Map(props.filtered.map((each) => [each.name, each.values])));

defineExpose({ focus: () => (trigger.value!.$el as HTMLElement).focus() });
</script>

<template>
  <Popover>
    <PopoverTrigger as-child>
      <Button ref="trigger" variant="outline" size="sm" data-filters>Filters{{ filtered.length ? ` · ${filtered.length}` : "" }}<ChevronDown aria-hidden="true" /></Button>
    </PopoverTrigger>
    <!-- Beside the graph, at the right edge, where it covers the least of what a filter changes. -->
    <PopoverAnchor v-if="citations.drawing" class="absolute end-0 top-0 h-8 w-px" />
    <PopoverContent :align="citations.drawing ? 'end' : 'start'" :collision-padding="8" aria-label="Filters" class="flex max-h-(--reka-popover-content-available-height) w-104 max-w-[calc(100vw-1rem)] flex-col p-0">
      <div class="flex items-baseline gap-2 border-b px-4 py-2">
        <h3 class="flex-1 text-sm font-semibold">Filters</h3>
        <span v-if="around" data-filters-total class="text-xs tabular-nums">{{ around.total }} of {{ around.linked }} papers</span>
      </div>
      <div class="flex min-h-0 flex-col gap-3 overflow-y-auto px-4 py-3">
        <PresetButtons v-if="narrow && !citations.drawing" :presets="network.presets" />
        <DirectionPickers v-if="narrow && around" />
        <p v-if="around" class="text-muted-foreground text-xs">These act on the papers around your choice. The papers you chose always stay.</p>
        <p class="text-muted-foreground text-xs">Under each name: how many papers have a value. A filter hides the others, unless it asks for unknown.</p>
        <component :is="CONTROLS[field.kind]" v-for="field in first" :key="`${field.kind} ${field.name}`" :field="field" :total="total" :values="values.get(field.name) ?? []" @set="citations.setFilter(field.name, $event)" />
        <details v-if="others.length" class="border-t pt-2">
          <summary class="cursor-pointer text-sm font-semibold">More filters <span class="text-muted-foreground font-normal">{{ others.length }}</span></summary>
          <div class="flex flex-col gap-3 pt-3">
            <component :is="CONTROLS[field.kind]" v-for="field in others" :key="`${field.kind} ${field.name}`" :field="field" :total="total" :values="values.get(field.name) ?? []" @set="citations.setFilter(field.name, $event)" />
          </div>
        </details>
      </div>
    </PopoverContent>
  </Popover>
</template>
