<script setup lang="ts">
import { ref } from "vue";

import type { FigureConventions } from "@/api/generated/figure/list";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import DraftDocument from "@/workspace/DraftDocument.vue";

// `onAdded` is a prop, not an emit: Vue drops an emit once the person has left the step, and the write may end after that.
const props = defineProps<{ draft: string; conventions: FigureConventions; onAdded?: () => void }>();
const open = ref(false);
const problem = ref("");

async function add(): Promise<void> {
  problem.value = "";
  try {
    if (await confirmThen("/api/draft/dossier/figure-conventions", { draft: props.draft }, { action: "Use figure conventions", open: false })) props.onAdded?.();
  } catch (error) {
    problem.value = writeProblem(error);
  }
}
</script>

<template>
  <section data-conventions aria-labelledby="conventions-title" class="flex flex-col items-start gap-2">
    <h2 id="conventions-title" class="text-base font-semibold">Figure conventions</h2>
    <p class="text-muted-foreground">What the figures of the papers you keep have in common, for the agent to draw yours in the same way.</p>
    <p>{{ conventions.said }}</p>
    <Button v-if="conventions.offered" size="sm" variant="outline" @click="add">Use figure conventions…</Button>
    <Button v-if="conventions.name" size="sm" variant="outline" :aria-expanded="open" @click="open = !open">{{ open ? "Close them" : "Read them" }}</Button>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <DraftDocument v-if="open && conventions.name" :draft="draft" :name="conventions.name" mode="read" read-only class="h-96 w-full" />
  </section>
</template>
