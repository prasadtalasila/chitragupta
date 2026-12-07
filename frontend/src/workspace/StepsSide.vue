<script setup lang="ts">
import ActionsBar from "@/actions/ActionsBar.vue";
import type { ActionId } from "@/actions/actions";
import { UNAVAILABLE, WHY_ID } from "@/actions/actions";
import type { StepsEntry, StepStage } from "@/api/generated/draft/dossier/status";
import StepBody from "@/steps/StepBody.vue";
import StepsRail from "@/steps/StepsRail.vue";
import type { StepsLoad } from "@/stores/steps";

defineProps<{ load: StepsLoad | undefined; entry: StepsEntry | null; stage: StepStage | null; selected: string; busy: Partial<Record<ActionId, boolean>> }>();
const emit = defineEmits<{ select: [stage: string]; run: [id: ActionId] }>();
</script>

<template>
  <div class="flex flex-col gap-3">
    <div role="status" :aria-busy="load?.state === 'loading' || undefined" class="text-sm empty:hidden">
      <p v-if="load?.state === 'loading' && !entry">Loading the draft's steps…</p>
      <p v-else-if="load?.state === 'error'">{{ load.problem }}</p>
      <p v-else-if="load?.state === 'offline'">The server is not answering; these steps were loaded earlier.</p>
    </div>
    <StepsRail v-if="entry" :entry="entry" :selected="selected" @select="emit('select', $event)" />
    <template v-if="entry && stage">
      <ActionsBar :where="stage.id" :busy="busy" :hidden="entry.agenda ? [] : ['recheck-agenda']" @run="emit('run', $event)" />
      <StepBody :entry="entry" :stage="stage" />
    </template>
    <p :id="WHY_ID" hidden>{{ UNAVAILABLE }}</p>
  </div>
</template>
