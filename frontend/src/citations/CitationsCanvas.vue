<script setup lang="ts">
import cytoscape, { type Core, type EventObject } from "cytoscape";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { focusShown } from "@/corpus/shown";
import { useClearOfPopup } from "@/panes/popup";
import { useCitationsStore } from "@/stores/citations";
import { useThemeStore } from "@/stores/theme";
import { readTokens } from "@/topics/palette";

import { elementsFor, LINE, marksFor, nodeId, structureOf, TEXT } from "./elements";
import { styleOf, TOKENS } from "./palette";
import { placesFor, viewOf } from "./places";
import { useShownCitation } from "./useShownCitation";

const props = defineProps<{ whole: CitationsNetwork; shown: CitationsNetwork }>();
const citations = useCitationsStore();
const theme = useThemeStore();
const { press, letGo, escaped, onArrival } = useShownCitation();
const host = useTemplateRef<HTMLElement>("host");
const hovered = ref<string | null>(null);
// A small graph fitted to a wide pane would draw its labels at poster size.
const FIT_MAX = 1.25;
const ZOOM_MIN = 0.05;
let cy: Core | null = null;

const label = computed(
  () => `The citation graph: ${props.shown.papers.length} papers and ${props.shown.edges.length} links shown. The Table lists the same papers. Click a paper for its details.`,
);
const marks = computed(() => marksFor(props.whole, props.shown, citations.settings.sel, hovered.value));

const clear = useClearOfPopup(
  host,
  () => {
    const node = cy!.getElementById(nodeId(citations.settings.sel!)).filter(":visible");
    return node.empty() ? [] : [node.renderedBoundingBox(), node.renderedBoundingBox({ includeLabels: false })];
  },
  (by) => cy!.panBy(by),
);

// Whatever the zoom, the chosen paper's names and links stay at least 9 and 1 pixels.
function legible(): void {
  cy!.batch(() => {
    cy!.nodes(".near").data("text", Math.max(TEXT, 9 / cy!.zoom()));
    cy!.edges(".near").data("line", Math.max(LINE, 1 / cy!.zoom()));
  });
}

function mark(): void {
  cy!.batch(() => marks.value.forEach((classes, id) => cy!.getElementById(id).classes(classes)));
  legible();
}

// A pane behind a tab has no size to fit to, so the fit waits for its first.
function fit(): void {
  Object.assign(citations, { viewport: null, fittedTo: null });
  const pane = { width: cy!.width(), height: cy!.height() };
  if (pane.width === 0 || cy!.nodes().empty()) return;
  cy!.viewport(viewOf(cy!.nodes(), pane, { min: ZOOM_MIN, max: FIT_MAX }));
  citations.fittedTo = pane.width;
  clear();
}

// The width alone: a filter's chips change the height, and a filter must not move the view.
function refit(): void {
  const width = cy!.width();
  const untouched = citations.viewport === null || citations.fittedTo !== null;
  if (untouched && width !== 0 && width !== citations.fittedTo) fit();
}

function left(): void {
  host.value!.removeAttribute("title");
  hovered.value = null;
}

function draw(): void {
  left();
  const elements = elementsFor(props.whole);
  const key = structureOf(props.whole);
  const moved = citations.placed?.key !== key;
  if (moved) citations.placed = { key, at: placesFor(elements) };
  const { at } = citations.placed!;
  cy!.elements().remove();
  cy!.add(elements);
  cy!.nodes().positions((node) => ({ ...at[node.id()]! }));
  mark();
  if (moved) fit();
  else refit();
}

function tapped(event: EventObject): void {
  // cytoscape cancels the mouse press that would bring the focus here, and Esc needs it.
  host.value!.focus({ preventScroll: true });
  left();
  press(event.target.data("paper"));
}

function pointed(event: EventObject): void {
  host.value!.title = event.target.data("title");
  hovered.value = event.target.data("paper");
}

function listen(): void {
  cy!.on("viewport", () => (citations.viewport = { zoom: cy!.zoom(), pan: { ...cy!.pan() } }));
  cy!.on("zoom", legible);
  cy!.on("resize", refit);
  cy!.on("dragpan scrollzoom pinchzoom", () => (citations.fittedTo = null));
  cy!.on("tap", "node", tapped);
  cy!.on("tap", (event) => {
    if (event.target === cy) letGo();
  });
  cy!.on("mouseover", "node", pointed);
  cy!.on("mouseout", "node", left);
  cy!.on("dragfree", "node", (event) => (citations.placed!.at[event.target.id()] = { ...event.target.position() }));
}

const painted = () => styleOf(readTokens(host.value!, TOKENS));

onMounted(() => {
  cy = cytoscape({ container: host.value, style: painted(), minZoom: ZOOM_MIN, maxZoom: 4 });
  if (citations.viewport) cy.viewport(citations.viewport);
  listen();
  draw();
});

// After the drawing is made, above, and the popup that closed with the arrival has given the focus back.
onArrival(async () => {
  await nextTick();
  clear();
  focusShown(host.value!);
});

watch(() => props.whole, draw);
watch(marks, mark);
watch(() => citations.settings.sel, clear, { flush: "post" });
watch(
  () => props.shown,
  (shown) => {
    if (hovered.value !== null && !shown.papers.some((paper) => paper.id === hovered.value)) left();
  },
);
// The importer rewrote the file after `whole` was read: a paper the table lists must be drawn too.
watch(
  () => props.shown,
  (shown) => {
    const drawn = new Set(props.whole.papers.map((paper) => paper.id));
    if (shown.papers.some((paper) => !drawn.has(paper.id))) citations.checkAgain();
  },
  { immediate: true },
);
watch(
  () => theme.dark,
  () => cy!.style(painted()),
);

onBeforeUnmount(() => {
  // cytoscape tells of a resize 100 ms late, which may be after this.
  cy!.removeAllListeners();
  cy!.destroy();
  cy = null;
});
</script>

<template>
  <div class="relative h-full min-h-64 w-full">
    <!-- cytoscape adds no <style> while this id exists; base.css holds the one rule it would add. -->
    <span id="__________cytoscape_stylesheet" hidden />
    <div ref="host" data-citation-canvas data-view-focus role="img" tabindex="0" :aria-label="label" class="h-full w-full" @keydown.esc="escaped" />
  </div>
</template>
