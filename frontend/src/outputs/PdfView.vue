<script setup lang="ts">
import type { PDFDocumentLoadingTask, PDFDocumentProxy, PDFPageProxy, RenderTask } from "pdfjs-dist";
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";

import { Button } from "@/components/ui/button";

import { type Box, placeOf } from "./pdfPoints";
import PdfTextLayer, { type Chosen, type Drawn } from "./PdfTextLayer.vue";

// `start`: the page to open at. `fitted`: open at the frame's width. `outline`: a passage's box, drawn on its page.
const props = defineProps<{ blob: Blob; start?: number; fitted?: boolean; outline?: { page: number; box: Box } | null }>();
defineEmits<{ chosen: [Chosen | null]; page: [{ page: number; text: boolean }] }>();

const STEP = 0.25;
const canvas = ref<HTMLCanvasElement | null>(null);
const frame = ref<HTMLElement | null>(null);
const doc = shallowRef<PDFDocumentProxy | null>(null);
let task: PDFDocumentLoadingTask | null = null;
let drawing: RenderTask | null = null;
const page = ref(1);
const scale = ref(1);
const problem = ref("");
const drawn = shallowRef<(Drawn & { height: number }) | null>(null);
const cited = ref<HTMLElement | null>(null);
const outlined = computed(() => {
  const on = drawn.value;
  return props.outline && on?.number === props.outline.page ? placeOf(props.outline.box, on.scale, on.height) : null;
});

// The CSP admits no 'wasm-unsafe-eval' and no blob: worker: pdf.js gets the
// bytes, a worker from this origin, and its JS image decoders from /pdfjs/.
async function opened(): Promise<PDFDocumentLoadingTask> {
  const [pdfjs, worker] = await Promise.all([import("pdfjs-dist"), import("pdfjs-dist/build/pdf.worker.min.mjs?url")]);
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
  const data = new Uint8Array(await props.blob.arrayBuffer());
  const base = new URL("pdfjs/", document.baseURI).href;
  return pdfjs.getDocument({ data, useWasm: false, wasmUrl: `${base}wasm/`, iccUrl: `${base}iccs/` });
}

// pdf.js refuses a second render on a canvas still drawing: the newest click wins, even while its page is fetched.
let asked = 0;
async function draw(): Promise<void> {
  const ticket = ++asked;
  drawing?.cancel();
  drawn.value = null;
  let mine: RenderTask | null = null;
  try {
    const shown = await doc.value!.getPage(page.value);
    if (ticket !== asked) return;
    drawing?.cancel();
    mine = drawing = painted(shown);
    await mine.promise;
    problem.value = "";
  } catch (error) {
    // A page a newer one, or closing, overtook is no problem of this one's.
    if (ticket === asked && (error as Error).name !== "RenderingCancelledException") problem.value = `This page could not be drawn: ${(error as Error).message}`;
  } finally {
    if (drawing === mine) drawing = null;
  }
}

function painted(shown: PDFPageProxy): RenderTask {
  const viewport = shown.getViewport({ scale: scale.value * window.devicePixelRatio });
  const target = canvas.value!;
  target.width = viewport.width;
  target.height = viewport.height;
  target.style.width = `${viewport.width / window.devicePixelRatio}px`;
  drawn.value = { page: shown, number: page.value, scale: scale.value, height: viewport.height / window.devicePixelRatio };
  return shown.render({ canvas: target, viewport });
}

async function go(next: number): Promise<void> {
  page.value = next;
  await draw();
}

async function zoom(next: number): Promise<void> {
  scale.value = Math.max(STEP, next);
  await draw();
}

async function fit(): Promise<void> {
  const width = (await doc.value!.getPage(page.value)).getViewport({ scale: 1 }).width;
  const { paddingLeft, paddingRight } = getComputedStyle(frame.value!);
  await zoom((frame.value!.clientWidth - (parseFloat(paddingLeft) || 0) - (parseFloat(paddingRight) || 0)) / width);
}

// Once: a reader who scrolled or zoomed since keeps their place.
const stop = watch(cited, (found) => {
  stop();
  found!.scrollIntoView({ block: "center" });
});

onMounted(async () => {
  try {
    task = await opened();
    doc.value = await task.promise;
    page.value = Math.min(Math.max(1, props.start ?? 1), doc.value.numPages);
    await (props.fitted ? fit() : draw());
  } catch (error) {
    problem.value = `This PDF could not be drawn: ${(error as Error).message}`;
  }
});
onBeforeUnmount(() => {
  asked++;
  void task?.destroy();
});
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div v-if="doc" role="toolbar" aria-label="PDF pages and zoom" class="flex flex-wrap items-center gap-1 border-b px-2 py-1 text-xs">
      <Button size="sm" variant="ghost" aria-label="Previous page" :disabled="page <= 1" @click="go(page - 1)">◀</Button>
      <span data-page aria-live="polite">{{ page }} / {{ doc.numPages }}</span>
      <Button size="sm" variant="ghost" aria-label="Next page" :disabled="page >= doc.numPages" @click="go(page + 1)">▶</Button>
      <Button size="sm" variant="ghost" aria-label="Zoom out" :disabled="scale <= STEP" @click="zoom(scale - STEP)">−</Button>
      <span data-zoom>{{ Math.round(scale * 100) }}%</span>
      <Button size="sm" variant="ghost" aria-label="Zoom in" @click="zoom(scale + STEP)">+</Button>
      <Button size="sm" variant="ghost" @click="fit">Fit width</Button>
    </div>
    <p v-if="problem" role="alert" class="text-destructive p-3 text-sm">{{ problem }}</p>
    <div ref="frame" tabindex="0" role="region" aria-label="The PDF's page" class="bg-muted min-h-0 flex-1 overflow-auto p-3">
      <div class="relative mx-auto w-fit bg-white shadow">
        <canvas ref="canvas" class="block" :aria-label="`Page ${page} of the PDF`" role="img" />
        <PdfTextLayer :drawn="drawn" @chosen="$emit('chosen', $event)" @page="$emit('page', $event)" />
        <div v-if="outlined" ref="cited" data-cited class="pointer-events-none absolute rounded-sm outline-2 outline-offset-2 outline-blue-600" :style="outlined" />
      </div>
    </div>
  </div>
</template>
