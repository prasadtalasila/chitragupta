<script setup lang="ts">
import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import { onBeforeUnmount, onMounted, ref, shallowRef } from "vue";

import { Button } from "@/components/ui/button";

const props = defineProps<{ blob: Blob }>();

const STEP = 0.25;
const canvas = ref<HTMLCanvasElement | null>(null);
const frame = ref<HTMLElement | null>(null);
const doc = shallowRef<PDFDocumentProxy | null>(null);
let task: PDFDocumentLoadingTask | null = null;
let drawing: RenderTask | null = null;
const page = ref(1);
const scale = ref(1);
const problem = ref("");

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
  const shown = await doc.value!.getPage(page.value);
  if (ticket !== asked) return;
  drawing?.cancel();
  const viewport = shown.getViewport({ scale: scale.value * window.devicePixelRatio });
  const target = canvas.value!;
  target.width = viewport.width;
  target.height = viewport.height;
  target.style.width = `${viewport.width / window.devicePixelRatio}px`;
  const mine = shown.render({ canvas: target, viewport });
  drawing = mine;
  try {
    await mine.promise;
    problem.value = "";
  } catch (error) {
    if ((error as Error).name !== "RenderingCancelledException") problem.value = `This page could not be drawn: ${(error as Error).message}`;
  } finally {
    if (drawing === mine) drawing = null;
  }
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
  await zoom(frame.value!.clientWidth / width);
}

onMounted(async () => {
  try {
    task = await opened();
    doc.value = await task.promise;
    await draw();
  } catch (error) {
    problem.value = `This PDF could not be drawn: ${(error as Error).message}`;
  }
});
onBeforeUnmount(() => void task?.destroy());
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
    <div ref="frame" class="bg-muted min-h-0 flex-1 overflow-auto p-3">
      <canvas ref="canvas" class="mx-auto block bg-white shadow" :aria-label="`Page ${page} of the PDF`" role="img" />
    </div>
  </div>
</template>
