<script setup lang="ts">
import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import type { StepsLoad } from "@/stores/steps";

import type { Group } from "./catalogue";
import StepMenu from "./StepMenu.vue";

const advanced = defineModel<boolean>("advanced", { required: true });
defineProps<{ load: StepsLoad | undefined; entry: StepsEntry | null; ticked: readonly string[]; current: string; only?: Group | null; staleRender?: boolean; asides?: Readonly<Record<string, string | undefined>>; next?: string | null }>();
const emit = defineEmits<{ select: [id: string]; tick: [id: string]; palette: [] }>();
</script>

<template>
  <div class="flex flex-col gap-3">
    <div role="status" :aria-busy="load?.state === 'loading' || undefined" class="text-sm empty:hidden">
      <p v-if="load?.state === 'loading' && !entry">Loading the draft's steps…</p>
      <p v-else-if="load?.state === 'error'">{{ load.problem }}</p>
      <p v-else-if="load?.state === 'offline'">The server is not answering; these steps were loaded earlier.</p>
    </div>
    <p v-if="entry && !entry.known" class="text-sm">{{ entry.reason }}</p>
    <StepMenu
      v-model:advanced="advanced"
      :ticked="ticked"
      :current="current"
      :entry="entry"
      :only="only"
      :stale-render="staleRender"
      :asides="asides"
      :next="next"
      @select="emit('select', $event)"
      @tick="emit('tick', $event)"
      @palette="emit('palette')"
    />
  </div>
</template>
