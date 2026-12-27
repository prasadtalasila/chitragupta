<script setup lang="ts">
import { defineAsyncComponent, onMounted, ref, watch } from "vue";

import type { DossierBriefPayload } from "@/api/generated/draft/dossier/brief";
import { getSectionEvidence, getSections } from "@/api/notes";
import { writeProblem } from "@/api/problems";
import { EVIDENCE_MD } from "@/dossier/descriptions";
import DraftDocument from "@/workspace/DraftDocument.vue";

// markdown-it and KaTeX load with the first text, as in every document.
const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));

const props = defineProps<{ draft: string }>();
// The section whose papers alone are shown; empty shows the whole file.
const section = defineModel<string>("section", { required: true });
const titles = ref<string[]>([]);
const brief = ref<DossierBriefPayload | null>(null);
const problem = ref("");
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);
let asked = 0;

async function read(): Promise<void> {
  const mine = ++asked;
  [brief.value, problem.value] = [null, ""];
  if (!section.value) return;
  try {
    const found = await getSectionEvidence(props.draft, section.value);
    if (mine === asked) brief.value = found;
  } catch (error) {
    if (mine === asked) problem.value = writeProblem(error);
  }
}

async function readTitles(): Promise<void> {
  titles.value = await getSections(props.draft).then((found) => found.sections.map(({ title }) => title), () => []);
}

watch(section, read, { immediate: true });
onMounted(readTitles);
defineExpose({
  reload: async () => {
    await Promise.all([read(), readTitles(), shown.value?.reload()]);
  },
});
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-2">
    <p data-evidence-says class="text-muted-foreground text-sm">Read only here: the agent keeps evidence.md. To change it, ask the agent, or open the file in a text editor.</p>
    <label v-if="titles.length" class="flex flex-wrap items-center gap-2 text-sm">
      Section
      <select v-model="section" data-evidence-section class="border-input bg-background h-9 min-w-0 flex-1 basis-56 rounded-md border px-2 sm:max-w-md">
        <option value="">All sections</option>
        <option v-for="title in titles" :key="title" :value="title">{{ title }}</option>
      </select>
    </label>
    <DraftDocument v-if="!section" ref="shown" :draft="draft" :name="EVIDENCE_MD" mode="read" read-only class="min-h-0 flex-1" />
    <template v-else>
      <p v-if="problem" data-evidence-problem role="alert" class="text-destructive text-sm break-words whitespace-pre-line">{{ problem }}</p>
      <p v-else-if="!brief" data-evidence-reading role="status" class="text-sm">Reading the evidence…</p>
      <template v-else>
        <p v-if="brief.missing.length" data-evidence-missing class="text-sm">Nothing is kept for: {{ brief.missing.join(", ") }}</p>
        <p v-if="!brief.blocks.length && !brief.missing.length" data-evidence-none class="text-sm">No evidence is kept for this section.</p>
        <div v-if="brief.blocks.length" data-section-evidence class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md border">
          <MarkdownRead :draft="draft" :text="brief.blocks.map(({ block }) => block).join('\n\n')" :unknown="[]" fields class="min-h-0 flex-1" />
        </div>
      </template>
    </template>
  </div>
</template>
