<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

defineProps<{ why: string }>();
</script>

<!-- aria-disabled, not disabled: a disabled button gets no focus, so its tooltip could never show. -->
<template>
  <Tooltip>
    <TooltipTrigger as-child>
      <Button variant="outline" size="sm" aria-disabled="true" @click.prevent.stop>
        <slot />
      </Button>
    </TooltipTrigger>
    <TooltipContent>{{ why }}</TooltipContent>
  </Tooltip>
</template>
