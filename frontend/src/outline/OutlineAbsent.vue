<script setup lang="ts">
import { computed, ref } from "vue";

import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { plural } from "@/paper/labels";
import { useLandingStore } from "@/stores/landing";

import type { Outline } from "./useOutline";

const props = defineProps<{ outline: Outline }>();
const landing = useLandingStore();
const problem = ref<string | null>(null);
const draft = computed(() => props.outline.draft.value!);
const headings = computed(() => props.outline.headings.value);

async function start(route: string, body: Record<string, unknown>, action: string): Promise<void> {
  problem.value = null;
  try {
    if (await confirmThen(route, body, { action, open: false })) await props.outline.wrote();
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

const fromHeadings = () => start("/api/draft/dossier/skeleton", { draft: draft.value }, "Start from the draft's headings");

async function empty(): Promise<void> {
  const genre = await landing.lookup((entries) => entries.find((entry) => entry.draft === draft.value)?.genre ?? null);
  await start("/api/draft/dossier/init/outline", { draft: draft.value, genre }, "Start empty");
}
</script>

<template>
  <section data-outline-absent aria-labelledby="no-outline" class="flex flex-col items-start gap-3 text-sm">
    <h4 id="no-outline" class="font-semibold">No outline yet</h4>
    <p class="text-muted-foreground">An outline is your plan: per section, a brief, claims, queries and picks. It is optional.</p>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" data-from-headings :disabled="!headings" aria-describedby="from-headings" @click="fromHeadings">Start from the draft's headings</Button>
      <Button size="sm" variant="outline" data-start-empty @click="empty">Start empty</Button>
    </div>
    <p id="from-headings" class="text-muted-foreground text-xs">
      {{ headings ? `Copies ${plural(headings, "heading")} from the draft into outline.md. The draft does not change.` : "The draft has no headings to start from yet." }}
    </p>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
  </section>
</template>
