<script setup lang="ts">
import { CircleAlert, CircleCheck } from "lucide-vue-next";
import { computed, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import DraftName from "@/drafts/DraftName.vue";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { useAgentStore } from "@/stores/agent";
import { useLandingStore } from "@/stores/landing";

const MARKS = { pass: "the citation check passes", fail: "the citation check fails", unchecked: "not checked yet" } as const;

const agent = useAgentStore();
const landing = useLandingStore();
const binding = computed(() => agent.holding === null ? null : agent.session!.binding);
const key = ref<string | null>(null);

watch(
  () => binding.value?.draft,
  async (draft) => {
    key.value = draft ? await landing.lookup((entries) => keyOf(draft, entries)) : null;
  },
  { immediate: true },
);
</script>

<template>
  <div v-if="!agent.superseded" data-agent-grant class="flex shrink-0 flex-col gap-1 border-b px-3 py-1.5 text-xs">
    <p v-if="binding" class="flex items-center gap-1">
      Writes:
      <RouterLink v-if="key" :to="draftUrl(key)" class="underline underline-offset-2"><DraftName :draft="binding.draft" /></RouterLink>
      <DraftName v-else :draft="binding.draft" />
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
