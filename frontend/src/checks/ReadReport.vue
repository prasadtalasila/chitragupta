<script setup lang="ts">
import { defineAsyncComponent, ref, watch } from "vue";

import { getOutput } from "@/api/outputs";
import { writeProblem } from "@/api/problems";

// Loaded on the first report: markdown-it and KaTeX stay out of the page's own chunk.
const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));

// `modified`: a run rewrites the report in place, so it is read again when that moves. `only`: a paper, and nothing
// but the entries naming it is shown.
const props = defineProps<{ draft: string; name: string; path: string; modified: string | null; only?: string }>();
const text = ref<string | null>(null);
const failed = ref("");
const matched = ref<number | null>(null);
let asked = 0;

watch(
  () => [props.path, props.modified],
  async () => {
    const mine = ++asked;
    failed.value = "";
    try {
      const read = await (await getOutput(props.path)).text();
      if (mine === asked) text.value = read;
    } catch (error) {
      if (mine === asked) failed.value = writeProblem(error, "file");
    }
  },
  { immediate: true },
);
</script>

<template>
  <section data-whole-report :aria-label="`The whole ${name} report`" class="flex w-full flex-col gap-2">
    <p v-if="failed" role="alert" class="text-destructive">{{ failed }}</p>
    <p v-else-if="text === null" role="status">Loading the report…</p>
    <template v-else>
      <p v-if="only && matched === 0" data-only-none role="status" class="text-muted-foreground">No entry in this report names {{ only }}</p>
      <div v-show="!only || matched !== 0" class="flex max-h-[65vh] flex-col rounded-md border">
        <MarkdownRead class="min-h-0" :draft="draft" :text="text" :unknown="[]" :only="only" @matched="matched = $event" />
      </div>
    </template>
  </section>
</template>
