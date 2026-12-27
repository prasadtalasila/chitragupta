<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";

import type { DossierBriefPayload } from "@/api/generated/draft/dossier/brief";
import type { RecordedSection } from "@/api/generated/draft/dossier/sections";
import { getSectionEvidence, getSections } from "@/api/notes";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { EVIDENCE_MD } from "@/dossier/descriptions";
import DraftDocument from "@/workspace/DraftDocument.vue";

// markdown-it and KaTeX load with the first text, as in every document.
const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));

const props = defineProps<{ draft: string }>();
// The section whose papers alone are shown; empty shows the whole file.
const section = defineModel<string>("section", { required: true });
const emit = defineEmits<{ sections: [] }>();
// What sections.md holds, by the names its evidence is asked for with: the draft's headings may have changed since.
// Null until it is read, and where it cannot be.
const recorded = ref<RecordedSection[] | null>(null);
const unread = ref("");
const note = computed(() => recorded.value?.find(({ title }) => title === section.value)?.note);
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

async function readSections(): Promise<void> {
  const found = await getSections(props.draft).catch(() => null);
  [recorded.value, unread.value] = [found?.recorded ?? null, found?.notes.join("\n") ?? ""];
}

watch(section, read, { immediate: true });
onMounted(readSections);
defineExpose({
  reload: async () => {
    await Promise.all([read(), readSections(), shown.value?.reload()]);
  },
});
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-2">
    <p data-evidence-says class="text-muted-foreground text-sm">Read only here: the agent keeps evidence.md. To change it, ask the agent, or open the file in a text editor.</p>
    <label v-if="recorded?.length" class="flex flex-wrap items-center gap-2 text-sm">
      Section
      <select v-model="section" data-evidence-section class="border-input bg-background h-9 min-w-0 flex-1 basis-56 rounded-md border px-2 sm:max-w-md">
        <option value="">All sections</option>
        <option v-for="{ title } in recorded" :key="title" :value="title">{{ title }}</option>
      </select>
    </label>
    <p v-else-if="unread" data-sections-note class="text-sm break-words whitespace-pre-line">{{ unread }}</p>
    <div v-else-if="recorded" data-no-sections class="flex flex-wrap items-center gap-2 text-sm">
      <p>sections.md holds no section yet, so the evidence of one section cannot be shown. Write it from the draft first.</p>
      <Button size="sm" variant="outline" @click="emit('sections')">Go to Sections</Button>
    </div>
    <p v-if="note" data-evidence-note class="text-sm">{{ note }}</p>
    <DraftDocument v-if="!section" ref="shown" :draft="draft" :name="EVIDENCE_MD" mode="read" read-only class="min-h-0 flex-1" />
    <template v-else>
      <p v-if="problem" data-evidence-problem role="alert" class="text-destructive text-sm break-words whitespace-pre-line">{{ problem }}</p>
      <p v-else-if="!brief" data-evidence-reading role="status" class="text-sm">Reading the evidence…</p>
      <template v-else>
        <p v-if="brief.missing.length" data-evidence-missing class="text-sm">Nothing is kept for: {{ brief.missing.join(", ") }}</p>
        <p v-if="!brief.blocks.length && !brief.missing.length" data-evidence-none class="text-sm">sections.md lists no paper for this section.</p>
        <div v-if="brief.blocks.length" data-section-evidence class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-md border">
          <MarkdownRead :draft="draft" :text="brief.blocks.map(({ block }) => block).join('\n\n')" :unknown="[]" fields class="min-h-0 flex-1" />
        </div>
      </template>
    </template>
  </div>
</template>
