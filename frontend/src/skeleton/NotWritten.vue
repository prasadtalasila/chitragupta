<script setup lang="ts">
import { computed } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { getDraftText } from "@/api/draftText";
import { Button } from "@/components/ui/button";
import { bufferKey, buffers } from "@/editor/buffers";
import { plural } from "@/paper/labels";
import { usePointsStore } from "@/stores/points";

import { pointsIn } from "./rows";
import { useExpand } from "./useExpand";

// Content's place while the draft file holds points: they are never shown as if they were prose.
const props = defineProps<{ draft: string; stage: NonNullable<StepsEntry["stage"]> }>();
const emit = defineEmits<{ go: []; kept: [] }>();
const store = usePointsStore();
const counted = computed(() => {
  const { points } = store.of(props.draft);
  return points ? ` of ${plural(pointsIn(points), "point")}` : "";
});
const words = computed(() => {
  if (props.stage === "skeleton-planned") return "The agent writes a skeleton first: one point and one cited sentence per paragraph, for you to cut and reorder.";
  if (props.stage === "expanding") return "It is being written from the skeleton you approved, and is shown here once it is finished.";
  return `This draft is still a skeleton${counted.value}. Settle and reorder them first, then expand.`;
});
const { busy, problem, expand } = useExpand({
  draft: () => props.draft,
  expect: async () => (await getDraftText(props.draft)).expect,
  unsaved: () => buffers.has(bufferKey(props.draft)),
  kept: () => emit("kept"),
});
</script>

<template>
  <section data-not-written aria-labelledby="not-written" class="mx-auto mt-6 flex w-full max-w-xl flex-col gap-3 p-4 text-sm">
    <h3 id="not-written" class="text-lg font-semibold">The full draft is not written yet</h3>
    <p class="text-muted-foreground">{{ words }}</p>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" variant="outline" data-go-skeleton @click="emit('go')">Go to the skeleton</Button>
      <Button v-if="stage === 'skeleton'" size="sm" data-expand :disabled="busy" @click="expand">Expand to a full draft</Button>
    </div>
    <p v-if="problem" role="alert" data-expand-problem class="text-destructive">{{ problem }}</p>
  </section>
</template>
