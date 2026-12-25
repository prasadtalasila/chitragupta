<script setup lang="ts">
import { defineAsyncComponent } from "vue";

import { Button } from "@/components/ui/button";
import { platformOf } from "@/keys/shortcuts";
import { useAgentStore } from "@/stores/agent";

import { PROMPT_ID } from "./keys";

// Loaded once the agent lists its models, to keep it out of the initial JS (the 170 KB budget).
const ModelControl = defineAsyncComponent(() => import("./ModelControl.vue"));

const agent = useAgentStore();
const send = platformOf(navigator) === "mac" ? "Cmd+Enter" : "Ctrl+Enter";
</script>

<template>
  <form class="flex flex-col gap-2 border-t p-3" @submit.prevent="agent.send()">
    <label :for="PROMPT_ID" class="text-sm font-medium">Message the agent</label>
    <textarea
      :id="PROMPT_ID"
      v-model="agent.draftText"
      :data-pane-focus="agent.waiting ? undefined : ''"
      :inert="agent.waiting || undefined"
      rows="3"
      aria-describedby="agent-prompt-hint"
      class="border-input bg-background min-h-16 w-full resize-y rounded-md border p-2 text-sm"
      :class="{ 'opacity-50': agent.waiting }"
    />
    <p v-if="agent.notice" role="alert" class="text-sm">{{ agent.notice }}</p>
    <div class="flex items-center gap-2">
      <div class="me-auto flex min-w-0" :inert="agent.waiting || undefined">
        <ModelControl v-if="agent.models" :models="agent.models" />
        <p id="agent-prompt-hint" :class="agent.models ? 'sr-only' : 'text-muted-foreground text-xs'">{{ send }} sends</p>
      </div>
      <Button v-if="agent.running || agent.background" type="button" variant="outline" size="sm" @click="agent.stop()">Stop</Button>
      <Button type="submit" size="sm" :title="`${send} sends`" :disabled="!agent.canSend" :inert="agent.waiting || undefined">Send</Button>
    </div>
  </form>
</template>
