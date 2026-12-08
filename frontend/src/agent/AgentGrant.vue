<script setup lang="ts">
import { CircleAlert, CircleCheck } from "lucide-vue-next";
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import DraftName from "@/drafts/DraftName.vue";
import { useAgentStore } from "@/stores/agent";

const MARKS = { pass: "the citation gate passes", fail: "the citation gate fails", unchecked: "not gated yet" } as const;

const agent = useAgentStore();
const binding = computed(() => agent.session?.binding ?? null);
</script>

<template>
  <div data-agent-grant class="flex shrink-0 flex-col gap-1 border-b px-3 py-1.5 text-xs">
    <p v-if="binding" class="flex items-center gap-1">
      Writes:
      <RouterLink :to="`/draft/${binding.draft}`" class="underline underline-offset-2"><DraftName :draft="binding.draft" /></RouterLink>
      <CircleAlert v-if="binding.gate === 'fail'" data-gate="fail" class="size-3.5" aria-hidden="true" />
      <CircleCheck v-else-if="binding.gate === 'pass'" data-gate="pass" class="size-3.5" aria-hidden="true" />
      <span class="sr-only">, {{ MARKS[binding.gate] }}</span>
    </p>
    <p v-else>Reads only</p>
    <div v-if="agent.scopeNotice" class="flex flex-col items-start gap-1">
      <p role="alert">{{ agent.scopeNotice }}</p>
      <Button variant="outline" size="xs" @click="agent.scopeNotice = null">Dismiss</Button>
    </div>
  </div>
</template>
