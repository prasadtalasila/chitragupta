<script setup lang="ts">
import { computed, inject, onMounted, reactive, ref, shallowRef, watch } from "vue";

import { dataUrlOf, getFigure } from "@/api/dossierFile";
import { step } from "@/lib/roving";
import { holderOf, useTableBoxes } from "@/lib/tableBoxes";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { onWords } from "./chosenBlock";
import { CITE, citeListeners } from "./cited";
import { chooseIn, citedLinesIn, keepOnly, targetIn } from "./focus";
import { patchChildren } from "./patch";
import { createReadFolds } from "./outlineFolds";
import { applyTint, clearTint, type Tinted } from "./tint";
import TintAuthor from "./TintAuthor.vue";
import { createRenderer, type Figure, renderMarkdown } from "./render";

defineOptions({ inheritAttrs: false });
const props = defineProps<{
  draft: string;
  text: string;
  unknown: readonly string[];
  marked?: string;
  only?: string;
  figure?: (path: string) => Promise<Blob>;
  tint?: readonly Tinted[];
  shown?: readonly string[];
  // The text is an outline: its sections and picks fold, its picks at first.
  outline?: boolean;
  lower?: number;
  fields?: boolean;
  chosen?: number | null;
}>();
const emit = defineEmits<{ edit: [line: number]; chosen: [line: number | null]; scrolled: []; matched: [count: number] }>();
const ledger = useLedgerTitlesStore();
const md = createRenderer();
const citeHost = inject(CITE, null);
const figures = reactive<Record<string, Figure>>({});
const asked = new Set<string>();
const root = ref<HTMLElement | null>(null);
const reachTables = useTableBoxes(root);
const cites = citeListeners(citeHost, root);
const folds = props.outline ? createReadFolds(() => root.value!) : null;

const rendered = computed(() => renderMarkdown(md, props.text, { titles: ledger.titles, unknown: new Set(props.unknown), figures, marked: props.marked, bare: citeHost?.active, untitled: citeHost?.active, lower: props.lower, fields: props.fields }));
const aimed = ref<{ line: number | null; key: string } | null>(null);

async function fetchFigure(path: string): Promise<void> {
  try {
    const blob = await (props.figure ?? ((asked: string) => getFigure(props.draft, asked)))(path);
    figures[path] = path.endsWith(".txt") ? { kind: "text", text: await blob.text() } : { kind: "image", url: await dataUrlOf(blob) };
  } catch {
    figures[path] = { kind: "absent" };
  }
}

watch(
  () => rendered.value.wanted,
  (wanted) => {
    for (const path of wanted.filter((found) => !asked.has(found))) {
      asked.add(path);
      void fetchFigure(path);
    }
  },
  { immediate: true },
);

function blocks(): HTMLElement[] {
  return [...root.value!.querySelectorAll<HTMLElement>(":scope > [data-line]:not([data-folded], [hidden])")];
}

// A redraw (the ledger's titles, a figure arriving) replaces only the blocks whose HTML it changes; focus inside a
// replaced block moves to the new block at its line, and focus inside a kept block stays where it is.
let focused: { line: string; anchor?: string } | null = null;
watch(
  () => rendered.value.html,
  () => {
    const active = document.activeElement as HTMLElement | null;
    const block = blocks().find((found) => found.contains(active));
    focused = block ? { line: block.dataset.line!, anchor: active!.dataset.anchor } : null;
  },
);

let drawn = new Map<string, Element>();

// One block in the tab order at a time; the arrows move between them.
function draw(): void {
  drawn = patchChildren(root.value!, drawn, rendered.value.html);
  const all = blocks();
  const block = all.find((found) => found.dataset.line === focused?.line);
  all.forEach((found, index) => (found.tabIndex = (block ? found === block : index === 0) ? 0 : -1));
  const anchored = focused?.anchor === undefined ? null : block?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(focused.anchor)}"]`);
  if (anchored) anchored.tabIndex = -1;
  if (!root.value!.contains(document.activeElement)) (anchored ?? block)?.focus({ preventScroll: true });
  focused = null;
  reachTables();
  decorate();
}
watch(() => rendered.value.html, draw, { flush: "post" });

function lineOf(target: EventTarget | null): number | null {
  const block = (target as Element | null)?.closest<HTMLElement>("[data-line]");
  return block ? Number(block.dataset.line) : null;
}

function onKeydown(event: KeyboardEvent): void {
  const all = blocks();
  const index = all.indexOf(holderOf(event.target as HTMLElement));
  if (index === -1) return;
  if (event.key === "Enter") {
    event.preventDefault();
    emit("edit", Number(all[index]!.dataset.line));
    return;
  }
  const next = step(event.key, index, all.length);
  if (next === null) return;
  event.preventDefault();
  all[index]!.tabIndex = -1;
  all[next]!.tabIndex = 0;
  all[next]!.focus();
}

function decoded(text: string): string {
  try {
    return decodeURIComponent(text);
  } catch {
    return text;
  }
}

// A link to a heading of this draft scrolls to it; the URL's hash is the router's, so it never changes here.
function follow(event: MouseEvent): void {
  const href = (event.target as Element).closest("a")?.getAttribute("href");
  if (!href?.startsWith("#") || href.startsWith("#/")) return;
  event.preventDefault();
  const anchor = decoded(href.slice(1));
  const heading = [...root.value!.querySelectorAll<HTMLElement>("[data-anchor]")].find((found) => found.dataset.anchor === anchor);
  if (!heading) return;
  folds?.reveal(heading);
  heading.tabIndex = -1;
  blocks().forEach((block) => (block.tabIndex = block === heading ? 0 : -1));
  root.value!.scrollTop = heading.offsetTop;
  heading.focus({ preventScroll: true });
}

const tapped = shallowRef<HTMLElement | null>(null);
let byTouch = false;

function onPointerup(event: PointerEvent): void {
  byTouch = event.pointerType === "touch";
}

// The author waits for the click, which no scroll or long press ends in, and which not every browser says was a touch.
function onClick(event: MouseEvent): void {
  follow(event);
  const words = onWords(event, root.value!);
  emit("chosen", words ? lineOf(event.target) : null);
  tapped.value = byTouch && words ? (event.target as Element).closest<HTMLElement>("mark.agent-tint, .agent-tint-block") : null;
  if (tapped.value) citeHost?.close();
}
// Both take Esc, and one Esc closes one thing: the later of the two to open is the one that stays.
watch(() => citeHost?.shown, (shown) => shown && (tapped.value = null));

function onScroll(): void {
  tapped.value = null;
  emit("scrolled");
}

function topLine(): number {
  const top = root.value!.getBoundingClientRect().top;
  const seen = blocks().find((block) => block.getBoundingClientRect().bottom > top);
  return seen ? Number(seen.dataset.line) : 1;
}

function scrollToLine(line: number): void {
  const before = blocks().filter((block) => Number(block.dataset.line) <= line);
  const block = before.at(-1);
  root.value!.scrollTop = block ? block.offsetTop : 0;
}

// The top, in the scrolled content, of the deepest rendered block whose lines start at or before `line`: the block
// that holds it, as the blocks partition the text.
function topAt(line: number): number {
  const block = blocks().findLast((found) => Number(found.dataset.line) <= line);
  if (!block) return 0;
  const inner = [...block.querySelectorAll<HTMLElement>("[data-line]")].findLast((found) => Number(found.dataset.line) <= line) ?? block;
  return inner.getBoundingClientRect().top - root.value!.getBoundingClientRect().top + root.value!.scrollTop;
}

// A redrawn block is a new element: the target and the filter are put back on it.
function decorate(): void {
  tapped.value = null;
  const kept = keepOnly(root.value!, props.only);
  if (props.only !== undefined) emit("matched", kept);
  if (aimed.value) targetIn(root.value!, aimed.value.line, aimed.value.key);
  chooseIn(root.value!, props.chosen ?? null);
  if (props.tint) applyTint(root.value!, props.tint, props.shown!);
  else clearTint(root.value!);
  folds?.draw(props.text, ledger.keys);
}
watch(() => props.only, decorate, { flush: "post" });
watch(() => [props.tint, props.shown], decorate, { flush: "post" });
watch(() => props.chosen, (line) => chooseIn(root.value!, line ?? null), { flush: "post" });
if (folds) watch(() => ledger.keys, decorate, { flush: "post" });

function target(line: number | null, key: string, moveFocus = true): void {
  aimed.value = { line, key };
  const found = targetIn(root.value!, line, key);
  if (!found) return;
  folds?.reveal(found);
  const block = blocks().find((candidate) => candidate.contains(found));
  blocks().forEach((candidate) => (candidate.tabIndex = candidate === block ? 0 : -1));
  if (found !== block) found.tabIndex = -1;
  root.value!.scrollTop += found.getBoundingClientRect().top - root.value!.getBoundingClientRect().top;
  if (moveFocus) found.focus({ preventScroll: true });
}

onMounted(() => {
  void ledger.load();
  draw();
});
defineExpose({ topLine, scrollToLine, citedLines: (key: string) => citedLinesIn(root.value!, key), target, el: () => root.value!, topAt, scroller: () => root.value! });
</script>

<template>
  <div v-bind="$attrs" ref="root" data-read class="help-article draft-read relative h-full overflow-y-auto px-4 py-2" @pointerup="onPointerup" @click="onClick" @keydown="onKeydown" @scroll="onScroll" :data-cites="citeHost?.active || undefined" v-on="cites" />
  <TintAuthor v-if="tapped" :tinted="tapped" @close="tapped = null" />
</template>
