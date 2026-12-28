<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";

import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";

import { HELD_ID, useHold } from "./hold";

// `name`: the dossier's file shown, and none is the draft. Drawn only while the draft is held.
const props = defineProps<{ draft: string; name?: string | null }>();
const agent = useAgentStore();
const { mine, why } = useHold(() => props.draft);
const back = ref<InstanceType<typeof Button> | null>(null);

// The button goes with the hold: a keyboard goes on from the view shown.
onBeforeUnmount(() => {
  const button = back.value?.$el as HTMLElement | undefined;
  if (button && button === document.activeElement) button.closest("[data-pane]")?.querySelector<HTMLElement>("[aria-pressed=true]")?.focus();
});
</script>

<template>
  <div class="flex flex-col gap-1">
    <div class="flex items-center gap-2">
      <p :id="HELD_ID" data-held class="text-muted-foreground text-xs">{{ why(name ?? null) }}</p>
      <Button v-if="mine" ref="back" data-take-back-here size="xs" variant="outline" class="shrink-0" @click="agent.bind(null)">Take back</Button>
    </div>
    <p v-if="mine && agent.scopeNotice" data-take-back-refused role="alert" class="text-destructive text-sm">{{ agent.scopeNotice }}</p>
  </div>
</template>
