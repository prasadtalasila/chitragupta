<script setup lang="ts">
import { computed, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";

// Arriving by a link, a reload or Back binds nothing: the banner offers the bind instead.
const props = defineProps<{ draft: string; title: string }>();
const agent = useAgentStore();
const problem = ref("");
const bound = computed(() => agent.session?.binding?.draft === props.draft);

async function bind(): Promise<void> {
  const refused = await agent.claim(props.draft);
  problem.value = refused ? noticeOf(refused) : "";
}
</script>

<template>
  <div v-if="!bound" role="region" aria-label="Draft scope" class="flex flex-wrap items-center gap-2 border-b px-3 py-2 text-sm">
    <p>The agent may not write this draft.</p>
    <Button variant="outline" size="sm" class="h-auto min-h-8 text-left break-all whitespace-normal" @click="bind">Let the agent write {{ title }}</Button>
    <p v-if="problem" role="alert" class="text-destructive w-full">{{ problem }}</p>
  </div>
</template>
