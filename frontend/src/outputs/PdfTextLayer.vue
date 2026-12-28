<script setup lang="ts">
import type { PDFPageProxy, TextLayer } from "pdfjs-dist";
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

import "./pdf-text.css";
import { type Point, pointsOf } from "./pdfPoints";

export interface Drawn {
  page: PDFPageProxy;
  number: number;
  scale: number;
}

export interface Chosen {
  page: number;
  points: Point[];
  words: string;
}

// The page on the canvas, or null while another is on its way.
const props = defineProps<{ drawn: Drawn | null }>();
const emit = defineEmits<{ chosen: [Chosen | null]; page: [{ page: number; text: boolean }] }>();

const SETTLED_MS = 150;
const layer = ref<HTMLElement | null>(null);
let text: TextLayer | null = null;
let asked = 0;

function clear(): void {
  text?.cancel();
  text = null;
  for (const line of layer.value!.querySelectorAll(":scope > :not(.pdf-text-end)")) line.remove();
}

async function lay(drawn: Drawn | null): Promise<void> {
  const ticket = ++asked;
  clear();
  emit("chosen", null);
  if (!drawn) return;
  const none = { items: [], styles: {}, lang: null };
  const [pdfjs, content] = await Promise.all([import("pdfjs-dist"), drawn.page.getTextContent().catch(() => none)]);
  if (ticket !== asked) return;
  // The CSS scale: the canvas's own holds the screen's pixel ratio too.
  const viewport = drawn.page.getViewport({ scale: drawn.scale });
  const lines = document.createElement("div");
  text = new pdfjs.TextLayer({ textContentSource: content, container: lines, viewport });
  try {
    await text.render();
  } catch {
    // Cancelled, or text pdf.js cannot lay out: the drawn page stands without it.
  }
  if (ticket !== asked) return;
  layer.value!.style.setProperty("--min-font-size", lines.style.getPropertyValue("--min-font-size") || "1");
  layer.value!.prepend(...lines.childNodes);
  emit("page", { page: drawn.number, text: content.items.some((item) => "str" in item && item.str.trim() !== "") });
}

function scaled(drawn: Drawn | null): void {
  for (const [name, value] of [["--total-scale-factor", String(drawn?.scale ?? 1)], ["--scale-round-x", "1px"], ["--scale-round-y", "1px"]] as const) layer.value!.style.setProperty(name, value);
}

// The part of the selection on this page, or null.
function chosenRange(): Range | null {
  const selection = document.getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0).cloneRange();
  const here = layer.value!;
  if (!range.intersectsNode(here)) return null;
  if (!here.contains(range.startContainer)) range.setStart(here, 0);
  if (!here.contains(range.endContainer)) range.setEnd(here, here.childNodes.length);
  return range;
}

function read(): void {
  if (!props.drawn) return;
  const { number, scale } = props.drawn;
  const range = chosenRange();
  const words = range?.toString().trim() ?? "";
  const points = words ? pointsOf([...range!.getClientRects()], layer.value!.getBoundingClientRect(), scale) : [];
  if (points.length) emit("chosen", { page: number, points, words });
  // A press on a button outside empties the selection too, and that button acts on it.
  else if (pressedHere) emit("chosen", null);
}

let pressedHere = false;
let settling: ReturnType<typeof setTimeout> | undefined;
function pressed(event: Event): void {
  pressedHere = layer.value!.contains(event.target as Node);
}
function changed(): void {
  clearTimeout(settling);
  settling = setTimeout(read, SETTLED_MS);
}
// By hand and on mousedown, not pointerdown: the browser has by then found where the selection starts, so a drag may
// start in the margin.
const held = () => layer.value!.classList.add("selecting");
const released = () => layer.value!.classList.remove("selecting");

onMounted(() => {
  document.addEventListener("pointerdown", pressed, true);
  document.addEventListener("keydown", pressed, true);
  document.addEventListener("pointerup", released);
  document.addEventListener("selectionchange", changed);
});
onBeforeUnmount(() => {
  asked++;
  text?.cancel();
  clearTimeout(settling);
  document.removeEventListener("pointerdown", pressed, true);
  document.removeEventListener("keydown", pressed, true);
  document.removeEventListener("pointerup", released);
  document.removeEventListener("selectionchange", changed);
});
watch(() => props.drawn, (drawn) => (scaled(drawn), void lay(drawn)), { flush: "post" });
</script>

<template>
  <div ref="layer" data-text-layer class="pdf-text" @mousedown="held">
    <div class="pdf-text-end" />
  </div>
</template>
