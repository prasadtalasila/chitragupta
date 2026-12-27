<script setup lang="ts">
import { computed } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useShowPane } from "@/composables/useShowPane";
import { useAgentStore } from "@/stores/agent";
import HandMoveDialog from "@/workspace/HandMoveDialog.vue";
import { useHand } from "@/workspace/useHand";

const HAND_FIRST = "The agent writes in this draft's dossier, so hand it the draft first.";

// `needed`: a note is missing or out of date, or no pattern is written. `waits`: why nothing may be asked for now.
const props = defineProps<{ draft: string; stage?: StepsEntry["stage"]; needed: boolean; waits: string | null }>();
const agent = useAgentStore();
const fill = useFillPrompt();
const show = useShowPane();
const { hand, handOrAsk, moving, unsaved, bound, problem } = useHand(() => props.draft, () => props.stage === "skeleton-planned");
const holds = computed(() => bound.value === props.draft);
const why = computed(() => props.waits ?? (!agent.session ? "The agent is not connected." : (agent.cannotHand ?? (holds.value ? null : HAND_FIRST))));

// Steps 1 and 2 of that page, and no more of it.
async function ask(): Promise<void> {
  const request = `Read the papers to write like that the style.md of ${props.draft} lists. Follow steps 1 and 2 of docs/writing-standards/styles/learnt-style.md: write a style note for each paper whose note is missing or stale, then fill the Observed section, and add each pattern that clashes with a writing standard under Conflicts. Change nothing else in style.md, and do not change the draft.`;
  // Asked for twice, it is in the box once.
  if (agent.draftText.includes(request)) await show("agent");
  else await fill(request, "Request added to the prompt");
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-2">
    <p v-if="why" id="ask-why" class="text-muted-foreground text-xs">{{ why }}</p>
    <Button v-if="agent.session && !holds" data-style-hand size="sm" variant="outline" :disabled="!agent.canHand || waits !== null" :aria-describedby="waits || agent.cannotHand ? 'ask-why' : undefined" @click="handOrAsk">Hand to agent</Button>
    <Button data-ask-read size="sm" :variant="needed ? 'default' : 'outline'" :disabled="why !== null" :aria-describedby="why ? 'ask-why' : undefined" @click="ask">Ask the agent to read them</Button>
    <p v-if="problem" role="alert" class="text-destructive basis-full">{{ problem }}</p>
    <HandMoveDialog v-model:open="moving" v-model:unsaved="unsaved" :draft="draft" :bound="bound" @confirm="hand" @saved="handOrAsk" />
  </div>
</template>
