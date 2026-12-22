<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";

import BooleanFilter from "./BooleanFilter.vue";
import ChoiceFilter from "./ChoiceFilter.vue";
import type { Filtered } from "./filters";
import PresetButtons from "./PresetButtons.vue";
import RangeFilter from "./RangeFilter.vue";
import TextFilter from "./TextFilter.vue";

const CONTROLS = { choice: ChoiceFilter, range: RangeFilter, boolean: BooleanFilter, text: TextFilter };
const KINDS = ["choice", "range", "boolean", "text"] as const;

const props = defineProps<{ network: CitationsNetwork; filtered: readonly Filtered[] }>();
const citations = useCitationsStore();
const layout = useLayoutStore();
const trigger = ref<InstanceType<typeof Button> | null>(null);
const fields = computed(() => KINDS.flatMap((kind) => props.network.fields.filter((field) => field.kind === kind)));
const values = computed(() => new Map(props.filtered.map((each) => [each.name, each.values])));

defineExpose({ focus: () => (trigger.value!.$el as HTMLElement).focus() });
</script>

<template>
  <Popover>
    <PopoverTrigger as-child>
      <Button ref="trigger" variant="outline" size="sm" data-filters>Filters{{ filtered.length ? ` · ${filtered.length}` : "" }}<ChevronDown aria-hidden="true" /></Button>
    </PopoverTrigger>
    <PopoverContent align="start" :collision-padding="8" aria-label="Filters" class="flex max-h-(--reka-popover-content-available-height) w-104 max-w-[calc(100vw-1rem)] flex-col p-0">
      <h3 class="border-b px-4 py-2 text-sm font-semibold">Filters</h3>
      <div class="flex min-h-0 flex-col gap-3 overflow-y-auto px-4 py-3">
        <PresetButtons v-if="layout.tier === 'narrow'" :presets="network.presets" />
        <p class="text-muted-foreground text-xs">Under each name: how many papers have a value. A filter hides the others, unless it asks for unknown.</p>
        <component :is="CONTROLS[field.kind]" v-for="field in fields" :key="`${field.kind} ${field.name}`" :field="field" :total="network.total" :values="values.get(field.name) ?? []" @set="citations.setFilter(field.name, $event)" />
      </div>
    </PopoverContent>
  </Popover>
</template>
