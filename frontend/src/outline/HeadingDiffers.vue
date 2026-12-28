<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";

import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import { writeProblem } from "@/api/problems";
import type { HeadingMismatch } from "@/api/skeleton";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { bufferKey, buffers } from "@/editor/buffers";
import { draftLocation } from "@/lib/draftUrls";
import { plural } from "@/paper/labels";
import HeadingChoice from "@/skeleton/HeadingChoice.vue";
import { renameInText } from "@/skeleton/renameInText";
import { usePointsStore } from "@/stores/points";
import { useHold } from "@/workspace/hold";

import { type Outline, UNSAVED } from "./useOutline";

const props = defineProps<{ outline: Outline; section: DossierOutlinePayload["sections"][number]; mismatch: HeadingMismatch }>();
const store = usePointsStore();
const router = useRouter();
const problem = ref<string | null>(null);
const draft = computed(() => props.outline.draft.value!);
const hold = useHold(() => draft.value);
const left = computed(() => store.isLeft(draft.value, props.mismatch));
const cut = computed(() => {
  const { queries, picks } = props.section;
  const found = [...(queries.length ? [queries.length === 1 ? "1 query" : `${queries.length} queries`] : []), ...(picks.length ? [plural(picks.length, "pick")] : [])];
  if (!found.length) return null;
  const one = queries.length + picks.length === 1;
  return `Its ${found.join(" and ")} ${one ? "is" : "are"} matched by heading, so ${one ? "it is" : "they are"} cut off until the two agree.`;
});

async function useDrafts(): Promise<void> {
  problem.value = null;
  try {
    const body = { draft: draft.value, old: props.mismatch.outline, new: props.mismatch.draft! };
    if (await confirmThen("/api/draft/dossier/rename-heading/apply", body, { action: "Use the draft's heading", open: false })) await props.outline.wrote();
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

// The heading changes in the draft's open text, which its own step then shows unsaved.
async function useOutlines(): Promise<void> {
  problem.value = null;
  try {
    const { getDraftText } = await import("@/api/draftText");
    const key = bufferKey(draft.value);
    const open = buffers.get(key);
    const found = open ?? (await getDraftText(draft.value));
    const text = renameInText(found.text, props.mismatch);
    if (text === null) {
      problem.value = `The draft's open text has no heading “${props.mismatch.draft}”.`;
      return;
    }
    buffers.set(key, { text, expect: found.expect });
    await router.push(await draftLocation(draft.value, { step: store.of(draft.value).points?.stage === "skeleton" ? "skeleton" : "content", mode: "edit" }));
  } catch (error) {
    problem.value = writeProblem(error);
  }
}
</script>

<template>
  <Button v-if="left" size="xs" variant="ghost" data-heading-left class="mt-1" @click="store.leave(draft, mismatch, false)">This heading differs from the draft</Button>
  <section v-else data-heading-differs :aria-label="`The heading ${section.heading} differs from the draft`" class="border-s-skeleton-foreground bg-background mt-2 rounded-md border border-s-4 p-2">
    <p class="text-skeleton-foreground mb-1 font-semibold">This heading differs from the draft</p>
    <HeadingChoice :mismatch="mismatch" size="sm" :waits="outline.dirty.value ? `${UNSAVED}.` : null" :shut="hold.why()" @draft="useDrafts" @outline="useOutlines" @leave="store.leave(draft, mismatch)">
      <p v-if="cut" class="text-muted-foreground">{{ cut }}</p>
    </HeadingChoice>
    <p v-if="problem" role="alert" class="text-destructive mt-1">{{ problem }}</p>
  </section>
</template>
