<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, ref } from "vue";

import type { VersionEntry } from "@/api/generated/draft/dossier/versions";
import { writeProblem } from "@/api/problems";
import { SAVE_FIRST, unsaved } from "@/carry/labels";
import { Button } from "@/components/ui/button";
import { open, save } from "@/outputs/files";
import { useShellStore } from "@/stores/shell";

import { type Diffed, diffed } from "./diff";
import { aboutOf, folderOf, refOf } from "./format";
import type { Runs } from "./runs";

const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));

const props = defineProps<{ draft: string; entry: VersionEntry; found: Diffed; runs: Runs }>();
const emit = defineEmits<{ close: [] }>();
const shell = useShellStore();
const shown = ref(props.found);
const making = ref(false);
const problem = ref("");
const heading = ref<HTMLElement | null>(null);
const name = computed(() => [`Changes since ${refOf(props.entry)}`, aboutOf(props.entry)].filter(Boolean).join(" · "));
const behind = unsaved(props.draft);

async function make(): Promise<void> {
  const version = folderOf(props.entry);
  // Named as this row's own run, so its Diff button can take focus if the report is closed meanwhile.
  await props.runs.run(`diff ${version}`, async () => {
    making.value = true;
    problem.value = "";
    shell.said = "";
    try {
      const made = await diffed(props.draft, version, true);
      if (!heading.value) return null;
      shown.value = made;
      if (made.pdf) shell.said = "Done: Make the PDF";
      await nextTick();
      if (document.activeElement === document.body) heading.value.focus();
    } catch (error) {
      problem.value = writeProblem(error);
    } finally {
      making.value = false;
    }
    return null;
  });
}

function act(): void {
  const { pdf } = shown.value;
  if (pdf) open(pdf.blob, window, URL);
  else void make();
}

function download(): void {
  const { blob, name: file } = shown.value.pdf!;
  save(blob, file, document, URL);
}

onMounted(() => heading.value!.focus());
</script>

<template>
  <section data-change-report :aria-label="name" class="bg-muted/40 flex shrink-0 flex-col gap-2 rounded-md border p-3">
    <header class="flex flex-wrap items-center gap-2">
      <h3 ref="heading" tabindex="-1" class="focus-visible:ring-ring me-auto rounded font-semibold outline-none focus-visible:ring-2">{{ name }}</h3>
      <!-- One button throughout, so focus stays on it when the PDF is there. -->
      <Button v-if="shown.changed" data-change-pdf size="sm" variant="outline" :disabled="runs.busy.value !== null && !making" :aria-busy="making || undefined" @click="act">{{ making ? "Making the PDF…" : shown.pdf ? "Open the PDF" : "Make the PDF" }}</Button>
      <Button v-if="shown.pdf" data-change-download size="sm" variant="outline" @click="download">Download</Button>
      <Button data-change-close size="sm" variant="outline" @click="emit('close')">Close</Button>
    </header>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <p v-if="behind" data-change-unsaved class="text-muted-foreground">{{ SAVE_FIRST }}</p>
    <MarkdownRead :draft="draft" :text="shown.text" :unknown="[]" class="bg-background max-h-[45vh] rounded-md border" />
  </section>
</template>
