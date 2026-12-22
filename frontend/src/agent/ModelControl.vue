<script setup lang="ts">
import { ChevronDown, TriangleAlert } from "lucide-vue-next";
import { computed, ref } from "vue";

import type { ModelsEvent } from "@/api/generated/webapp/agent-event";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useAgentStore } from "@/stores/agent";

import { labelOf, mismatchOf } from "./modelChoice";
import ModelPicker from "./ModelPicker.vue";

const props = defineProps<{ models: ModelsEvent }>();
const agent = useAgentStore();
const open = ref(false);
const label = computed(() => labelOf(props.models, agent.choice));
</script>

<template>
  <Popover v-model:open="open">
    <PopoverTrigger as-child>
      <button
        type="button"
        data-model-control
        :data-fixed="models.fixed || undefined"
        :class="['inline-flex min-h-8 min-w-0 items-center gap-1 rounded-md border px-2 text-xs', models.fixed && 'text-muted-foreground border-transparent']"
      >
        <TriangleAlert v-if="mismatchOf(models)" aria-hidden="true" class="size-3.5 shrink-0" />
        <span class="sr-only">Model and effort: </span><span class="truncate">{{ label }}</span>
        <ChevronDown v-if="!models.fixed" aria-hidden="true" class="size-3.5 shrink-0" />
      </button>
    </PopoverTrigger>
    <PopoverContent align="start" aria-label="Model and effort">
      <ModelPicker :models="models" @close="open = false" />
    </PopoverContent>
  </Popover>
</template>
