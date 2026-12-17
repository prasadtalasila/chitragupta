<script setup lang="ts">
import { onMounted, ref } from "vue";

import type { RenderedFile } from "@/api/generated/api/rendered-files";
import { getOutput } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { getRenderedMarkdown } from "@/api/rendered";
import { Button } from "@/components/ui/button";
import MarkdownRead from "@/document/MarkdownRead.vue";
import TexRead from "@/document/TexRead.vue";

import { nameOf, save } from "./files";
import PdfView from "./PdfView.vue";

const props = defineProps<{ draft: string | null; folder: string; file: RenderedFile; fixed?: boolean }>();
const emit = defineEmits<{ close: [] }>();

const KINDS: Readonly<Record<string, string>> = { md: "Markdown", tex: "LaTeX · math rendered", pdf: "PDF" };
const name = nameOf(props.file.path!);
const text = ref<string | null>(null);
const blob = ref<Blob | null>(null);
const problem = ref("");

function figure(path: string): Promise<Blob> {
  return getOutput(`${props.folder}/${path}`);
}

async function download(): Promise<void> {
  try {
    save(await getOutput(props.file.path!), name, document, URL);
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

onMounted(async () => {
  try {
    if (props.file.format === "md" && props.draft !== null) text.value = (await getRenderedMarkdown(props.draft)).text;
    else if (props.file.format === "md" || props.file.format === "tex") text.value = await (await getOutput(props.file.path!)).text();
    else blob.value = await getOutput(props.file.path!);
  } catch (error) {
    problem.value = writeProblem(error);
  }
});
</script>

<template>
  <section :aria-label="`Viewing ${name}`" data-output-viewer class="flex min-h-[24rem] flex-1 flex-col overflow-hidden rounded-md border">
    <header class="bg-muted flex flex-wrap items-center gap-2 border-b px-3 py-1.5 text-sm">
      <span class="font-semibold">{{ name }}</span>
      <span class="text-xs">{{ KINDS[file.format] }}</span>
      <span class="flex-1" />
      <Button size="sm" variant="outline" :aria-label="`Download ${name}`" @click="download">Download</Button>
      <Button v-if="!fixed" size="sm" variant="outline" aria-label="Close the viewer" @click="emit('close')">Close</Button>
    </header>
    <p v-if="problem" role="alert" class="text-destructive p-3 text-sm">{{ problem }}</p>
    <div v-else class="flex min-h-0 flex-1 flex-col overflow-auto">
      <MarkdownRead v-if="file.format === 'md' && text !== null" :draft="draft ?? ''" :text="text" :unknown="[]" :figure="figure" class="p-4" />
      <TexRead v-else-if="file.format === 'tex' && text !== null" :text="text" :unknown="[]" />
      <PdfView v-else-if="blob" :blob="blob" />
      <p v-else class="text-muted-foreground p-3 text-sm">Loading {{ name }}…</p>
    </div>
  </section>
</template>
