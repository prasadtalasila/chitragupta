<script setup lang="ts">
import { ref } from "vue";

import { Button } from "@/components/ui/button";
import { useStickToBottom } from "@/composables/useStickToBottom";
import { useAgentStore } from "@/stores/agent";

import ConversationItem from "./ConversationItem.vue";

const agent = useAgentStore();
const sentinel = ref<HTMLElement | null>(null);
const { atBottom, jump } = useStickToBottom(sentinel, () => agent.revision);
</script>

<template>
  <div class="flex flex-col gap-3">
    <p v-if="agent.earlier" class="text-muted-foreground text-xs">
      Earlier turns are not shown here; the agent still has them.
    </p>
    <ol aria-label="Conversation" class="flex flex-col gap-3">
      <ConversationItem v-for="item in agent.items" :key="item.key" :item="item" />
    </ol>
    <div ref="sentinel" class="h-px shrink-0" />
    <Button v-if="!atBottom" variant="secondary" size="sm" class="sticky bottom-0 self-center" @click="jump">
      Jump to latest
    </Button>
  </div>
</template>
