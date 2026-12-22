<script setup lang="ts">
import { computed } from "vue";

import type { ModelsEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { labelOf, optionOf, OWN, withModel } from "./modelChoice";

const props = defineProps<{ models: ModelsEvent }>();
const emit = defineEmits<{ close: [] }>();
const agent = useAgentStore();
const shell = useShellStore();
const SELECT = "border-input bg-background h-8 w-full min-w-0 truncate rounded-md border px-2 text-sm";
const efforts = computed(() => optionOf(props.models.options, agent.choice.model)?.efforts ?? []);

function valueOf(event: Event): string | null {
  return (event.target as HTMLSelectElement).value || null;
}

function startOver(): void {
  emit("close");
  shell.newConversationOpen = true;
}
</script>

<template>
  <div v-if="models.fixed" class="flex flex-col items-start gap-2 text-sm">
    <p class="font-semibold">{{ labelOf(models, agent.choice) }}</p>
    <p class="text-muted-foreground">To change these, start a new conversation.</p>
    <Button variant="outline" size="sm" @click="startOver">New conversation…</Button>
  </div>
  <div v-else class="flex flex-col gap-3 text-sm">
    <label class="flex flex-col gap-1 font-medium">
      Model
      <select data-model :class="SELECT" :value="agent.choice.model ?? ''" @change="agent.pick(withModel(models.options, agent.choice, valueOf($event)))">
        <option value="">{{ OWN }}</option>
        <option v-for="option in models.options" :key="option.id" :value="option.id">{{ option.name }}</option>
      </select>
    </label>
    <label v-if="efforts.length" class="flex flex-col gap-1 font-medium">
      Effort
      <select data-effort :class="SELECT" :value="agent.choice.effort ?? ''" @change="agent.pick({ ...agent.choice, effort: valueOf($event) })">
        <option value="">{{ OWN }}</option>
        <option v-for="effort in efforts" :key="effort" :value="effort">{{ effort }}</option>
      </select>
    </label>
    <p class="text-muted-foreground text-xs">Fixed once you send the first message.</p>
  </div>
</template>
