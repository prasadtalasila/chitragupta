<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

import { type Action, UNAVAILABLE, unavailable, WHY_ID } from "./actions";

const props = defineProps<{ action: Action; busy?: boolean; label?: string; off?: boolean }>();
const emit = defineEmits<{ run: [] }>();
const off = computed(() => props.off || unavailable(props.action));

function run(): void {
  if (!off.value) emit("run");
}
</script>

<!-- `off` is a read with nothing to read yet. The same element either way, so a write that lights up later moves nothing: aria-disabled, not disabled, keeps it focusable. -->
<template>
  <Tooltip :disabled="!off">
    <TooltipTrigger as-child>
      <Button
        variant="outline"
        size="sm"
        :data-action="action.id"
        :aria-label="label"
        :aria-disabled="off ? 'true' : undefined"
        :aria-describedby="off ? WHY_ID : undefined"
        :aria-busy="busy ? 'true' : undefined"
        :class="{ 'border-dashed': off }"
        @click="run"
      >
        {{ action.label }}
      </Button>
    </TooltipTrigger>
    <TooltipContent>{{ UNAVAILABLE }}</TooltipContent>
  </Tooltip>
</template>
