<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { FILLED_MARK } from "@/steps/marks";
import { useAgentStore } from "@/stores/agent";

import type { PrepMark } from "./catalogue";
import HandMoveDialog from "./HandMoveDialog.vue";
import { useHand } from "./useHand";

const props = defineProps<{ draft: string; marks: Record<"scope" | "outline" | "evidence", PrepMark>; titleOnly: boolean; bound: boolean; planned?: boolean }>();
const emit = defineEmits<{ select: [step: string, opens: Readonly<Record<string, string>>] }>();
const agent = useAgentStore();
const { hand, handOrAsk, moving, unsaved, bound: boundTo, problem } = useHand(() => props.draft, () => props.planned);

const STEPS = [
  { id: "scope", label: "Scope", mark: "scope", step: "scope", opens: {} },
  { id: "outline", label: "Outline", mark: "outline", step: "outline", opens: {} },
  { id: "evidence", label: "Pick evidence", mark: "evidence", step: "outline", opens: { retrieval: "open" } },
] as const;

const ICONS = { done: "✓", filled: FILLED_MARK.icon, empty: "○" } as const;
const WORDS = { done: ", done", filled: `, ${FILLED_MARK.words}`, empty: ", not done" } as const;

const DONE = { done: "true", filled: "filled", empty: "false" } as const;

const shown = computed(() => (props.titleOnly || props.planned) && !props.bound);
</script>

<template>
  <nav v-if="shown" data-prep-strip aria-label="Preparing this draft" class="flex flex-col gap-1 border-b px-3 py-2 text-sm">
    <ol class="flex flex-wrap items-center gap-3">
      <li data-prep-step="basics" data-done="true" class="flex items-center gap-1"><span aria-hidden="true">✓</span>Basics<span class="sr-only">, done</span></li>
      <li v-for="each in STEPS" :key="each.id" :data-prep-step="each.id" :data-done="DONE[marks[each.mark]]" class="flex items-center gap-1">
        <span aria-hidden="true">{{ ICONS[marks[each.mark]] }}</span>
        <button type="button" :data-prep-link="each.id" class="underline-offset-2 hover:underline" @click="emit('select', each.step, each.opens)">{{ each.label }}</button>
        <span class="sr-only">{{ WORDS[marks[each.mark]] }}</span>
      </li>
      <li data-prep-step="hand" data-done="false" class="flex items-center gap-1">
        <Button data-prep-hand size="sm" :disabled="!agent.canHand" :aria-describedby="agent.cannotHand ? 'prep-waits' : undefined" @click="handOrAsk">Hand to agent</Button>
        <span v-if="agent.cannotHand" id="prep-waits" class="text-muted-foreground text-xs">{{ agent.cannotHand }}</span>
      </li>
    </ol>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <HandMoveDialog v-model:open="moving" v-model:unsaved="unsaved" :draft="draft" :bound="boundTo" @confirm="hand" @saved="handOrAsk" />
  </nav>
</template>
