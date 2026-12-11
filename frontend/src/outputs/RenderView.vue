<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";

import type { RenderedFile } from "@/api/generated/api/rendered-files";
import { getOutput } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { useRenderedStore } from "@/stores/rendered";

import { nameOf, open, save } from "./files";
import OutputViewer from "./OutputViewer.vue";
import RenderForm from "./RenderForm.vue";
import { clock, sizeOf } from "./stamps";

export type Viewable = "pdf" | "md" | "tex";

const props = defineProps<{ draft: string }>();
const emit = defineEmits<{ wrote: [] }>();

const LABELS: Readonly<Record<string, string>> = { pdf: "PDF", md: "Markdown", tex: "LaTeX", docx: "Word" };
const VIEWABLE: readonly string[] = ["pdf", "md", "tex"];

const store = useRenderedStore();
const load = computed(() => store.drafts[props.draft]);
const files = computed(() => load.value?.files ?? null);
const present = computed(() => files.value!.files.filter((file) => file.path));
const formOpen = ref(false);
const rendering = ref(false);
const form = ref<InstanceType<typeof RenderForm> | null>(null);
const viewing = ref<Viewable | null>(null);
const busy = ref<string | null>(null);
const problem = ref("");

const stalest = computed(() => present.value.filter((file) => file.stale).map((file) => file.modified!).sort()[0]!);
const viewed = computed(() => files.value?.files.find((file) => file.format === viewing.value && file.path) ?? null);
const newest = computed(() => present.value.map((file) => file.modified!).sort().at(-1)!);

function when(iso: string): string {
  return clock(iso, new Date());
}

async function fetched(path: string, use: (blob: Blob) => void): Promise<void> {
  if (busy.value) return;
  busy.value = path;
  problem.value = "";
  try {
    use(await getOutput(path));
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    busy.value = null;
  }
}

function download(file: RenderedFile): Promise<void> {
  return fetched(file.path!, (blob) => save(blob, nameOf(file.path!), document, URL));
}

function openTab(file: RenderedFile): Promise<void> {
  return fetched(file.path!, (blob) => open(blob, window, URL));
}

async function rerenderNow(): Promise<void> {
  formOpen.value = true;
  await nextTick();
  form.value?.focus();
}

function rendered(): void {
  emit("wrote");
}

onMounted(() => void store.refresh(props.draft));
defineExpose({ viewing });
</script>

<template>
  <section class="flex min-h-0 flex-1 flex-col gap-3" aria-label="Render" data-render-view>
    <div data-render-status role="status" class="text-sm">
      <p v-if="!files && load?.state === 'loading'">Loading the rendered files…</p>
      <p v-else-if="!files && load?.problem" role="alert">{{ load.problem }}</p>
      <p v-else-if="!files && load?.state === 'offline'">The server is not answering.</p>
      <div v-else-if="files?.stale" class="flex flex-wrap items-center gap-2 rounded-md border border-amber-400 bg-amber-50 px-3 py-2 text-amber-950 dark:bg-amber-950 dark:text-amber-50">
        <span aria-hidden="true">⚠</span>
        <p class="flex-1"><strong>Draft changed since last render.</strong> Draft saved {{ when(files.draft_modified) }} · outputs from {{ when(stalest) }} — the files below are out of date.</p>
        <Button size="sm" @click="rerenderNow">Re-render now</Button>
      </div>
      <p v-else-if="files && present.length" class="rounded-md border border-green-300 bg-green-50 px-3 py-2 text-green-950 dark:bg-green-950 dark:text-green-50">
        <span aria-hidden="true">✓ </span><strong>Up to date.</strong> Outputs rendered {{ when(newest) }} from the current draft.
      </p>
      <p v-else-if="files" class="rounded-md border px-3 py-2"><strong>Not rendered yet.</strong> Re-render writes PDF, Markdown, LaTeX and Word.</p>
    </div>
    <p v-if="files && load?.problem" role="alert" class="text-destructive text-sm">{{ load.problem }}</p>
    <p v-else-if="files && load?.state === 'offline'" class="text-sm">The server is not answering; these files were read earlier.</p>
    <div class="flex flex-wrap items-center gap-2">
      <p class="text-muted-foreground min-w-0 flex-1 truncate text-xs">
        Output files<template v-if="files"> · <span class="font-mono">{{ files.folder }}</span></template>
      </p>
      <Button data-rerender size="sm" :variant="formOpen ? 'outline' : 'default'" :aria-expanded="formOpen" :disabled="rendering" @click="formOpen = !formOpen">↻ Re-render</Button>
    </div>
    <ul v-if="files" aria-label="Rendered files" class="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
      <li
        v-for="file in files.files"
        :key="file.format"
        :data-card="file.format"
        class="flex flex-col gap-1 rounded-md border p-2 text-sm"
        :class="[!file.path && 'text-muted-foreground border-dashed', viewing === file.format && 'border-primary ring-primary/30 ring-2']"
      >
        <p class="flex items-center gap-2 font-semibold">
          {{ LABELS[file.format] }}
          <span v-if="file.stale" class="rounded-full border border-amber-500 px-1.5 text-xs font-normal text-amber-700 dark:text-amber-300">old</span>
        </p>
        <template v-if="file.path">
          <p class="text-muted-foreground truncate font-mono text-xs">{{ nameOf(file.path) }} · {{ sizeOf(file.size!) }}</p>
          <div class="flex flex-wrap gap-1">
            <Button v-if="VIEWABLE.includes(file.format)" size="sm" :variant="viewing === file.format ? 'default' : 'outline'" :aria-label="`View ${nameOf(file.path)}`" :aria-pressed="viewing === file.format" @click="viewing = file.format as Viewable">View</Button>
            <Button size="sm" variant="outline" :aria-label="`Download ${nameOf(file.path)}`" :aria-busy="busy === file.path || undefined" @click="download(file)">Download</Button>
            <Button v-if="file.format === 'pdf'" size="sm" variant="outline" :aria-label="`Open ${nameOf(file.path)}`" title="Open in a new tab" @click="openTab(file)">↗</Button>
          </div>
        </template>
        <template v-else>
          <p class="text-xs">not rendered yet</p>
          <p class="text-xs">Re-render creates it</p>
        </template>
      </li>
    </ul>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <RenderForm v-if="formOpen" ref="form" :draft="draft" @rendered="rendered" @cancel="formOpen = false" @busy="rendering = $event" />
    <OutputViewer v-if="viewed" :key="`${viewed.path}@${viewed.modified}`" :draft="draft" :folder="files!.folder" :file="viewed" @close="viewing = null" />
  </section>
</template>
