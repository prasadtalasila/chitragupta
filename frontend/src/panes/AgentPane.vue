<script setup lang="ts">
import { computed } from "vue";

import AgentGrant from "@/agent/AgentGrant.vue";
import AgentHeader from "@/agent/AgentHeader.vue";
import ApprovalCard from "@/agent/ApprovalCard.vue";
import ConversationList from "@/agent/ConversationList.vue";
import { mismatchOf } from "@/agent/modelChoice";
import PromptBox from "@/agent/PromptBox.vue";
import { useCardFocus } from "@/agent/useCardFocus";
import { Button } from "@/components/ui/button";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useAgentStore } from "@/stores/agent";

import PaneSection from "./PaneSection.vue";

const agent = useAgentStore();
const announcement = useCardFocus(agent);
const mismatch = computed(() => mismatchOf(agent.models));
</script>

<template>
  <PaneSection pane="agent" title="Agent" scrolls="Agent messages">
    <template #start><PaneCollapse pane="agent" /></template>
    <template #end><AgentHeader /></template>
    <template #below><AgentGrant /></template>
    <p aria-live="assertive" class="sr-only">{{ announcement }}</p>
    <div v-if="agent.view === 'superseded'" class="flex flex-col items-start gap-2">
      <p>{{ agent.cannotHand }}</p>
      <Button variant="outline" size="sm" @click="agent.takeOver()">Start a new one in this tab</Button>
    </div>
    <div v-else-if="agent.view === 'error'" class="flex flex-col items-start gap-2">
      <p role="alert">{{ agent.problem }}</p>
      <p v-if="agent.notice" role="alert">{{ agent.notice }}</p>
      <Button variant="outline" size="sm" @click="agent.tryAgain()">Try again</Button>
    </div>
    <p v-else-if="agent.view === 'loading'" role="status">{{ agent.session?.note ?? "Starting the agent…" }}</p>
    <div v-else-if="agent.view === 'empty'" class="text-muted-foreground flex flex-col gap-2">
      <p>Ask the agent about your corpus and drafts, or to run a step of the pipeline.</p>
      <p>It asks you before it writes anything but a reader report.</p>
    </div>
    <template v-else>
      <p v-if="agent.view === 'offline'" role="status" class="mb-3 rounded-md border p-2">
        The server is not answering. Trying again…
      </p>
      <p v-if="mismatch" role="status" data-model-mismatch class="mb-3 rounded-md border p-2">
        You chose {{ mismatch.chosen }}. The agent is using {{ mismatch.running }}.
      </p>
      <!-- A waiting card blocks the conversation and the prompt box, never Stop or New conversation. -->
      <div :inert="agent.waiting || undefined" :class="{ 'opacity-50': agent.waiting }">
        <ConversationList />
      </div>
    </template>
    <template v-if="agent.view !== 'error' && agent.view !== 'superseded'" #footer>
      <ApprovalCard v-if="agent.pending[0]" :key="agent.pending[0].seq" :card="agent.pending[0]" />
      <PromptBox />
    </template>
  </PaneSection>
</template>
