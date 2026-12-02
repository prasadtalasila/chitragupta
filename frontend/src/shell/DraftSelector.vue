<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

const props = withDefaults(defineProps<{ scope?: string }>(), { scope: "read" });

const DRAFT = "draft:";

const shown = computed(() =>
  props.scope.startsWith(DRAFT) ? props.scope.slice(DRAFT.length) : "No draft: reading only",
);
</script>

<!-- aria-disabled, not disabled: a disabled button gets no focus, so its tooltip could never show. -->
<template>
  <Tooltip>
    <TooltipTrigger as-child>
      <Button variant="outline" size="sm" aria-disabled="true" class="max-w-64" @click.prevent>
        <span class="sr-only">Draft the conversation may write: </span>
        <span class="truncate">{{ shown }}</span>
      </Button>
    </TooltipTrigger>
    <TooltipContent>Not yet available in the webapp</TooltipContent>
  </Tooltip>
</template>
