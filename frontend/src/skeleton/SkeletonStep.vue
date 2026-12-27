<script setup lang="ts">
import { computed, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { bufferKey, buffers } from "@/editor/buffers";
import { GENRES } from "@/landing/genres";
import DraftDocument from "@/workspace/DraftDocument.vue";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import type { Mode } from "@/workspace/modes";

import SkeletonRecord from "./SkeletonRecord.vue";
import SkeletonStrip from "./SkeletonStrip.vue";

// `bare`: the draft holds no prose yet, so a skeleton can still be asked for.
const props = defineProps<{ draft: string; entry: StepsEntry | null; mode: Mode; bare: boolean }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: [] }>();
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);
const dirty = ref(buffers.has(bufferKey(props.draft)));
const problem = ref<string | null>(null);
const stage = computed(() => props.entry?.stage ?? null);
const askable = computed(() => props.bare && stage.value === null && GENRES.some(({ id, skeleton }) => skeleton && id === props.entry?.genre));

async function plan(): Promise<void> {
  problem.value = null;
  try {
    const body = { draft: props.draft, genre: props.entry!.genre };
    if (await confirmThen("/api/draft/dossier/init/skeleton", body, { action: "Ask for a skeleton first" })) emit("changed");
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

defineExpose({ reload: () => shown.value?.reload() });
</script>

<template>
  <p v-if="!entry" role="status" class="text-sm">Loading the draft's steps…</p>
  <div v-else-if="stage === 'skeleton'" class="flex h-full min-h-0 flex-col gap-2">
    <SkeletonStrip :draft="draft" :dirty="dirty" :expect="shown?.fingerprint() ?? ''" @kept="emit('changed')" />
    <DraftDocument ref="shown" :draft="draft" :mode="mode" skeleton class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="emit('changed')" @dirty="dirty = $event">
      <template #toolbar="{ fits, carry, carryBlocked, expect, editInView }">
        <DraftToolbar :draft="draft" :mode="mode" :fits="fits" :entry="entry" :expect="expect" :edit-in-view="editInView" :carry="carry" :carry-blocked="carryBlocked" :dirty="dirty" @mode="emit('mode', $event)" @changed="emit('changed')" />
      </template>
    </DraftDocument>
  </div>
  <SkeletonRecord v-else-if="entry.skeleton" :key="draft" :draft="draft" :expanding="stage === 'expanding'" @changed="emit('changed')" />
  <section v-else data-no-skeleton aria-labelledby="no-skeleton" class="mx-auto mt-6 flex w-full max-w-xl flex-col items-start gap-3 p-4 text-sm">
    <template v-if="stage === 'skeleton-planned'">
      <h3 id="no-skeleton" class="text-lg font-semibold">The skeleton is not written yet</h3>
      <p class="text-muted-foreground">Prepare the scope and the outline, then hand the draft to the agent. It writes one point and one cited sentence per paragraph, and stops there for you.</p>
    </template>
    <template v-else>
      <h3 id="no-skeleton" class="text-lg font-semibold">This draft has no skeleton</h3>
      <p class="text-muted-foreground">A skeleton is the draft's points alone, which you cut and reorder before any prose is written. It is optional.</p>
      <Button v-if="askable" size="sm" data-plan-skeleton @click="plan">Ask for a skeleton first</Button>
      <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    </template>
  </section>
</template>
