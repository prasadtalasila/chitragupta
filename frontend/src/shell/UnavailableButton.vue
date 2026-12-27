<script setup lang="ts">
import { useId } from "vue";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

defineOptions({ inheritAttrs: false });
// `said`: the id of an element that already says `why`; without it the reason is drawn after the button.
withDefaults(defineProps<{ why?: string; said?: string }>(), { why: "Not yet available in the webapp", said: undefined });
const reason = useId();
</script>

<!-- aria-disabled, not disabled: a disabled button gets no focus, so its tooltip could never show. -->
<template>
  <span class="inline-flex flex-wrap items-center gap-x-2 gap-y-0.5">
    <Tooltip>
      <TooltipTrigger as-child>
        <Button variant="outline" size="sm" aria-disabled="true" :aria-describedby="said ?? reason" class="opacity-50" v-bind="$attrs" @click.prevent>
          <slot />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{{ why }}</TooltipContent>
    </Tooltip>
    <span v-if="!said" :id="reason" class="text-muted-foreground text-xs">{{ why }}</span>
  </span>
</template>
