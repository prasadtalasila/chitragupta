<script setup lang="ts">
import { computed } from "vue";

import NextLine from "@/components/NextLine.vue";
import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";

import HandMoveDialog from "./HandMoveDialog.vue";
import { type DraftNextEntry, NEXT } from "./next";
import { useHand } from "./useHand";

const props = defineProps<{ draft: string; next: DraftNextEntry; current: string }>();
const emit = defineEmits<{ select: [step: string]; missing: [] }>();
const agent = useAgentStore();
const { hand, handOrAsk, moving, unsaved, bound, problem } = useHand(() => props.draft, () => false);

const hands = computed(() => props.next.rule === "unwritten");
const waits = computed(() => (hands.value ? agent.cannotHand : null));
const here = computed(() => NEXT[props.next.rule].step === props.current);
const label = computed(() => {
  if (props.next.rule === "gate" && !here.value) return "Open Content";
  // A button that only opens a step is not offered on that step.
  return here.value && !hands.value && props.next.rule !== "gate" ? null : NEXT[props.next.rule].label;
});

function go(): void {
  if (hands.value) handOrAsk();
  else if (here.value) emit("missing");
  else emit("select", NEXT[props.next.rule].step!);
}
</script>

<template>
  <NextLine :said="next.said">
    <span v-if="waits" id="next-waits" class="text-muted-foreground text-xs">{{ waits }}</span>
    <Button v-if="label" class="min-h-11" data-next-go :disabled="hands && !agent.canHand" :aria-describedby="waits ? 'next-waits' : undefined" @click="go">{{ label }}</Button>
    <p v-if="problem" role="alert" class="text-destructive w-full" data-next-problem>{{ problem }}</p>
    <HandMoveDialog v-if="hands" v-model:open="moving" v-model:unsaved="unsaved" :draft="draft" :bound="bound" @confirm="hand" @saved="handOrAsk" />
  </NextLine>
</template>
