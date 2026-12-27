<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";

import type { RenderedFile } from "@/api/generated/api/rendered-files";
import { getOutput } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import ChoiceMenu from "@/components/ChoiceMenu.vue";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import type { Query } from "@/runs/fields";
import { useRenderedStore } from "@/stores/rendered";

import EvidenceCard from "./EvidenceCard.vue";
import { LABELS, nameOf, open, save, VIEWABLE } from "./files";
import OutputViewer from "./OutputViewer.vue";
import RenderForm from "./RenderForm.vue";
import RenderProgress from "./RenderProgress.vue";
import { type Typed, useRenders } from "./renders";
import { clock, sizeOf } from "./stamps";

const props = defineProps<{ draft: string }>();

const CHOICES = [
  { id: "defaults", label: "Defaults", help: "All four files, with the citation style in config.toml and the standard page" },
  { id: "customize", label: "Customize…", help: "Opens the form" },
] as const;

const store = useRenderedStore();
const runs = useRenders().of(props.draft);
const load = computed(() => store.drafts[props.draft]);
const files = computed(() => load.value?.files ?? null);
const present = computed(() => files.value!.files.filter((file) => file.path));
const formOpen = ref(false);
const menu = ref<InstanceType<typeof ChoiceMenu> | null>(null);
const viewer = ref<InstanceType<typeof OutputViewer> | null>(null);
const viewing = ref<string | null>(null);
const busy = ref<string | null>(null);
const problem = ref("");

const failed = computed(() => (runs.rendering ? [] : runs.pills.filter((pill) => pill.state === "failed")));
const stalest = computed(() => present.value.filter((file) => file.stale).map((file) => file.modified!).sort()[0]!);
const own = computed(() => files.value?.files.find((file) => file.path && file.path === viewing.value) ?? null);
const viewed = computed(() => own.value ?? files.value?.evidence.files.find((file) => file.path && file.path === viewing.value) ?? null);
const newest = computed(() => present.value.map((file) => file.modified!).sort().at(-1)!);
const verb = computed(() => (files.value && !present.value.length ? "Render" : "Re-render"));
const staleShown = computed(() => Boolean(files.value?.stale) && !runs.rendering);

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

// The cards above can fill the pane, and the viewer would open below what shows.
async function view(file: RenderedFile): Promise<void> {
  viewing.value = file.path;
  await nextTick();
  (viewer.value!.$el as HTMLElement).scrollIntoView?.({ block: "nearest" });
}

function choose(id: string): void {
  if (id === "customize") formOpen.value = true;
  else render();
}

function close(): void {
  Object.assign(runs, { reopen: false, refused: {} });
  formOpen.value = false;
  menu.value!.focus();
}

function render(options: Query = {}, typed: Typed | null = null): void {
  close();
  void useRenders().render(props.draft, options, typed);
}

watch(
  () => runs.reopen,
  (again) => {
    if (again) formOpen.value = true;
  },
  { immediate: true },
);
onMounted(() => void store.refresh(props.draft));
</script>

<template>
  <section class="flex min-h-0 flex-1 flex-col gap-3" aria-label="Render" data-render-view>
    <div class="flex flex-wrap items-center gap-2 text-sm" :class="staleShown && 'rounded-md border border-amber-400 bg-amber-50 px-3 py-2 text-amber-950 dark:bg-amber-950 dark:text-amber-50'">
      <RenderProgress v-if="runs.rendering" :pills="runs.pills" class="min-w-0 flex-1" />
      <!-- Not a live region: the shell says how a render goes and ends, also once this page is left. -->
      <div data-render-status class="min-w-0" :class="!runs.rendering && 'flex-1 basis-60'">
        <template v-if="!runs.rendering">
          <p v-if="!files && load?.state === 'loading'">Loading the rendered files…</p>
          <p v-else-if="!files && load?.problem" role="alert">{{ load.problem }}</p>
          <p v-else-if="!files && load?.state === 'offline'">The server is not answering.</p>
          <p v-else-if="files?.stale"><span aria-hidden="true">⚠ </span><strong>Draft changed since last render.</strong> Draft saved {{ when(files.draft_modified) }} · outputs from {{ when(stalest) }} — the files below are out of date.</p>
          <p v-else-if="failed.length"><strong>Not every file was rendered.</strong></p>
          <p v-else-if="files && present.length" class="text-green-800 dark:text-green-300"><span aria-hidden="true">✓ </span><strong>Up to date.</strong> Outputs rendered {{ when(newest) }} from the current draft.</p>
          <p v-else-if="files"><strong>Not rendered yet.</strong> Render writes PDF, Markdown, LaTeX and Word.</p>
        </template>
      </div>
      <ChoiceMenu ref="menu" data-rerender :label="staleShown ? 'Re-render now' : verb" :choices="CHOICES" name="How to render" :busy="runs.rendering" @choose="choose" />
    </div>
    <ul v-if="failed.length" data-render-failed aria-label="Formats that failed" class="border-destructive/50 flex flex-col gap-2 rounded-md border px-3 py-2 text-sm">
      <li v-for="pill in failed" :key="pill.format" :data-failed-format="pill.format">
        <strong class="text-destructive"><span aria-hidden="true">✗ </span>{{ LABELS[pill.format] }}</strong>
        <span class="block break-words whitespace-pre-line">{{ ` ${pill.problem}` }}</span>
      </li>
    </ul>
    <RenderForm v-if="formOpen" :typed="runs.typed?.values ?? null" :refused="runs.refused" @render="render" @cancel="close" />
    <p v-if="files && load?.problem" role="alert" class="text-destructive text-sm">{{ load.problem }}</p>
    <p v-else-if="files && load?.state === 'offline'" class="text-sm">The server is not answering; these files were read earlier.</p>
    <p class="text-muted-foreground shrink-0 truncate text-xs">
      Output files<template v-if="files"> · <span class="font-mono">{{ files.folder }}</span></template>
    </p>
    <ul v-if="files" aria-label="Rendered files" class="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
      <li
        v-for="file in files.files"
        :key="file.format"
        :data-card="file.format"
        class="flex flex-col gap-1 rounded-md border p-2 text-sm"
        :class="[!file.path && 'text-muted-foreground border-dashed', file.path && viewing === file.path && 'border-primary ring-primary/30 ring-2']"
      >
        <p class="flex items-center gap-2 font-semibold">
          {{ LABELS[file.format] }}
          <span v-if="file.stale" class="rounded-full border border-amber-500 px-1.5 text-xs font-normal text-amber-700 dark:text-amber-300">old</span>
        </p>
        <template v-if="file.path">
          <p class="text-muted-foreground truncate font-mono text-xs">{{ nameOf(file.path) }} · {{ sizeOf(file.size!) }}</p>
          <div class="flex flex-wrap gap-1">
            <ToggleButton v-if="VIEWABLE.includes(file.format)" :aria-label="`View ${nameOf(file.path)}`" :pressed="viewing === file.path" @click="view(file)">View</ToggleButton>
            <Button size="sm" variant="outline" :aria-label="`Download ${nameOf(file.path)}`" :aria-busy="busy === file.path || undefined" @click="download(file)">Download</Button>
            <Button v-if="file.format === 'pdf'" size="sm" variant="outline" :aria-label="`Open ${nameOf(file.path)}`" title="Open in a new tab" @click="openTab(file)">↗</Button>
          </div>
        </template>
        <template v-else>
          <p class="text-xs">not rendered yet</p>
          <p class="text-xs">{{ verb }} creates it</p>
        </template>
      </li>
    </ul>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <EvidenceCard v-if="files" :draft="draft" :evidence="files.evidence" :making="runs.making" :problem="runs.evidenceProblem" :viewing="viewing" :busy="busy" @make="useRenders().makeEvidence(draft, $event)" @view="view" @download="download" />
    <OutputViewer v-if="viewed" ref="viewer" :key="`${viewed.path}@${viewed.modified}`" :draft="own && draft" :folder="files!.folder" :file="viewed" @close="viewing = null" />
  </section>
</template>
