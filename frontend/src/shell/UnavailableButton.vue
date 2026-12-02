<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ why?: string }>(), { why: "Not yet available in the webapp" });
</script>

<!-- aria-disabled, not disabled: a disabled button gets no focus, so its tooltip could never show. -->
<template>
  <Tooltip>
    <TooltipTrigger as-child>
      <Button variant="outline" size="sm" aria-disabled="true" v-bind="$attrs" @click.prevent>
        <slot />
      </Button>
    </TooltipTrigger>
    <TooltipContent>{{ why }}</TooltipContent>
  </Tooltip>
</template>
