<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import { assemblyOf } from "@/api/assemble";
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import { getOutput } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import OutputViewer from "@/outputs/OutputViewer.vue";
import { nameOf, open, save } from "@/outputs/files";
import { clock, sizeOf } from "@/outputs/stamps";

import type { Assembly } from "./assemble";
import { BOOK_CHOICE, firstChoice, FORMAT_LABELS, type Format, freshness, groups, offers } from "./read";
import { bookStageUrl } from "./stageUrl";

const props = defineProps<{ pipeline: SpecPipelinePayload; book: string; selected: string | null }>();

const assembly = ref<Assembly | null>(null);
const folder = ref("");
const loaded = ref(false);
const offline = ref(false);
const choice = ref<string | null>(null);
const format = ref<Format>("pdf");
const problem = ref("");
const busy = ref(false);

const shown = computed(() => groups(assembly.value!, props.pipeline));
const state = computed(() => freshness(assembly.value, props.pipeline));
const tabs = computed(() => offers(assembly.value!, choice.value!));
const tab = computed(() => tabs.value.find((found) => found.format === format.value)!);
const viewed = computed(() => (tab.value.path && tab.value.format !== "docx" ? { format: tab.value.format, path: `${folder.value}/${tab.value.path}`, size: null, modified: null, stale: false } : null));
const pdfs = computed(() => assembly.value!.files.filter((file) => file.kind === "book_pdf" || file.kind === "chapter_pdf"));
const built = computed(() => clock(assembly.value!.ended!, new Date()));
const figures = computed(() => `${folder.value}/formats`);

function pick(id: string | null): void {
  choice.value = assembly.value ? firstChoice(shown.value, id) : null;
  if (choice.value === null) return;
  if (!tabs.value.some((found) => found.format === format.value && found.path)) format.value = tabs.value.find((found) => found.path)?.format ?? "pdf";
}

function ofFile(file: Assembly["files"][number]): string {
  return file.kind === "book_pdf" ? BOOK_CHOICE : file.unit!;
}

async function load(): Promise<void> {
  try {
    const found = await assemblyOf(props.book);
    assembly.value = found.assembly;
    folder.value = found.folder;
    offline.value = false;
    pick(choice.value ?? props.selected);
  } catch {
    offline.value = true;
  } finally {
    loaded.value = true;
  }
}

async function fetched(path: string, use: (blob: Blob) => void): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  problem.value = "";
  try {
    use(await getOutput(`${folder.value}/${path}`));
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}

const download = (path: string) => fetched(path, (blob) => save(blob, nameOf(path), document, URL));
const newTab = (path: string) => fetched(path, (blob) => open(blob, window, URL));

onMounted(() => void load());
watch(() => props.selected, (id) => pick(id));
watch(() => props.pipeline, () => void load());
</script>

<template>
  <div class="flex min-h-0 flex-col gap-3 text-sm" data-read>
    <p v-if="offline" role="status" class="text-muted-foreground" data-read-offline>The server is not answering; this page asks again when you come back to it.</p>
    <p v-if="!loaded" role="status">Looking for the built book…</p>

    <template v-else-if="assembly === null && offline" />

    <section v-else-if="state.kind === 'never'" aria-label="Nothing to read" class="flex flex-wrap items-center gap-3 rounded-md border border-dashed p-3" data-never>
      <p class="min-w-0 flex-1"><strong>This book has not been assembled yet.</strong> Assembling builds the book as a PDF and each chapter as PDF, LaTeX, Markdown and Word, and they appear here.</p>
      <Button as-child><RouterLink :to="bookStageUrl('assemble', book)">Assemble ▸</RouterLink></Button>
    </section>

    <template v-else>
      <section v-if="state.kind === 'stale'" aria-label="Out of date" role="status" class="flex flex-wrap items-center gap-2 rounded-md border border-amber-400 bg-amber-50 px-3 py-2 text-amber-950 dark:bg-amber-950 dark:text-amber-50" data-stale>
        <span aria-hidden="true">⚠</span>
        <p class="min-w-0 flex-1"><strong>The built book is out of date.</strong> <span v-for="line in state.lines" :key="line">{{ line }} </span>What you read below is the last build.</p>
        <Button as-child size="sm"><RouterLink :to="bookStageUrl('assemble', book)">Assemble again ▸</RouterLink></Button>
      </section>
      <section v-else-if="state.kind === 'unfinished'" aria-label="The last assembly" role="status" class="flex flex-wrap items-center gap-2 rounded-md border border-amber-400 bg-amber-50 px-3 py-2 text-amber-950 dark:bg-amber-950 dark:text-amber-50" data-unfinished>
        <span aria-hidden="true">⚠</span>
        <p class="min-w-0 flex-1"><strong>The last assembly did not finish</strong> ({{ state.state }}), so the files below may be from an earlier build or missing.</p>
        <Button as-child size="sm"><RouterLink :to="bookStageUrl('assemble', book)">Assemble ▸</RouterLink></Button>
      </section>
      <p v-else-if="built" class="text-muted-foreground" data-current>Built {{ built }}; every chapter is as it was when the book was built.</p>

      <p v-if="!shown.length" class="text-muted-foreground" data-empty>Nothing was built to read: no book.pdf and no chapters.</p>
      <template v-else>
        <div class="flex flex-wrap items-center gap-3">
          <label class="flex items-center gap-2">
            <span class="text-muted-foreground">Show</span>
            <select class="border-input bg-background min-h-11 max-w-full rounded-md border px-2" data-show :value="choice" @change="pick(($event.target as HTMLSelectElement).value)">
              <template v-for="group in shown" :key="group.label">
                <optgroup v-if="group.label" :label="group.label">
                  <option v-for="found in group.choices" :key="found.id" :value="found.id">{{ found.label }} · {{ found.range }}</option>
                </optgroup>
                <template v-else>
                  <option v-for="found in group.choices" :key="found.id" :value="found.id">{{ found.label }} · {{ found.range }}</option>
                </template>
              </template>
            </select>
          </label>
          <div role="group" aria-label="Format" class="flex" data-formats>
            <ToggleButton
              v-for="found in tabs"
              :key="found.format"
              type="button"
              class="min-h-11 rounded-none first:rounded-s-md last:rounded-e-md"
              :pressed="tab.format === found.format"
              :aria-disabled="!found.path || undefined"
              :title="found.path ? undefined : `Not built: ${found.reason}`"
              :aria-describedby="found.path ? undefined : `not-built-${found.format}`"
              :data-format="found.format"
              @click="found.path && (found.format === 'docx' ? download(found.path) : (format = found.format))"
            >{{ FORMAT_LABELS[found.format] }}<span v-if="found.format === 'docx'" aria-hidden="true"> ↓</span></ToggleButton>
          </div>
          <span class="flex-1" />
          <Button v-if="tab.path" variant="outline" class="min-h-11" data-download :aria-busy="busy || undefined" @click="download(tab.path)">Download</Button>
          <Button v-if="tab.path && tab.format === 'pdf'" variant="outline" class="min-h-11" data-newtab @click="newTab(tab.path)">Open in a new tab ↗</Button>
        </div>
        <p class="text-muted-foreground" data-note>{{ tab.note }} <span v-if="tab.path" class="font-mono">{{ nameOf(tab.path) }}</span></p>
        <ul v-if="tabs.some((found) => !found.path)" aria-label="Not built" class="text-muted-foreground list-disc ps-5 text-xs" data-missing>
          <li v-for="found in tabs.filter((each) => !each.path)" :id="`not-built-${found.format}`" :key="found.format">{{ FORMAT_LABELS[found.format] }}: not built, {{ found.reason }}.</li>
        </ul>
        <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>

        <div class="flex min-h-0 flex-col gap-3 xl:flex-row">
          <div class="flex min-h-[24rem] min-w-0 flex-1 flex-col">
            <OutputViewer v-if="viewed" :key="viewed.path" :draft="null" :folder="tab.format === 'md' ? figures : folder" :file="viewed" fixed />
            <p v-else class="text-muted-foreground rounded-md border border-dashed p-3" data-nothing>
              <template v-if="tab.format === 'docx'">Word opens in Word: use the download button above.</template>
              <template v-else>Nothing built in this format for this part.</template>
            </p>
          </div>
          <section aria-label="Files" class="rounded-md border p-3 xl:w-72 xl:shrink-0" data-files>
            <h3 class="text-muted-foreground text-xs font-semibold uppercase">PDFs cut from the book</h3>
            <ul class="flex flex-col gap-1">
              <li v-for="file in pdfs" :key="file.path" :data-file="file.path" class="flex flex-wrap items-center gap-2">
                <Button variant="link" class="h-auto min-h-11 min-w-0 flex-1 justify-start px-0 break-all" @click="pick(ofFile(file)); format = 'pdf'">{{ file.path }}</Button>
                <span class="text-muted-foreground text-xs">{{ sizeOf(file.size) }}</span>
              </li>
            </ul>
            <p v-if="assembly?.chapters.some((chapter) => !chapter.pdf)" class="text-muted-foreground mt-2 text-xs">Chapters without a PDF of their own are not listed.</p>
          </section>
        </div>
      </template>
    </template>
  </div>
</template>
