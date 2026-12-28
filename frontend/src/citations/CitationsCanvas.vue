<script setup lang="ts">
import cytoscape, { type Core, type EventObject } from "cytoscape";
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, useTemplateRef, watch } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { focusShown } from "@/corpus/shown";
import { readTokens } from "@/graph/tokens";
import { findPointerAfresh } from "@/graph/pointer";
import { reducedMotion } from "@/lib/motion";
import { type Box, useClearOfPopup } from "@/panes/popup";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";
import { useThemeStore } from "@/stores/theme";

import { COUNTS, type Layout, layoutOf, MOST_PANES } from "./axes";
import AxisCounts from "./AxisCounts.vue";
import AxisYears from "./AxisYears.vue";
import CitationTip from "./CitationTip.vue";
import { elementsFor, nodeId, placeable } from "./elements";
import { columnFor, namesFor } from "./names";
import { styleOf, TOKENS } from "./palette";
import { useShownCitation } from "./useShownCitation";

// The strip the years stand in, its line included.
const YEARS = 26;
const COLUMN = 72;
const COLUMN_NARROW = 56;
const GLIDE = 300;
// The room a chosen paper's border takes.
const EDGE = 4;

const props = defineProps<{ network: CitationsNetwork }>();
const citations = useCitationsStore();
const screen = useLayoutStore();
const theme = useThemeStore();
const { press, letGo, escaped, onArrival } = useShownCitation();
const scroller = useTemplateRef<HTMLElement>("scroller");
const host = useTemplateRef<HTMLElement>("host");
const pane = reactive({ width: 0, height: 0 });
// Beyond the last paper, so that one at the edge can be scrolled out from under the popup; gone when it closes.
const room = reactive({ right: 0, bottom: 0 });
const pointed = ref<string | null>(null);
let cy: Core | null = null;

const chosen = computed(() => props.network.around!.chosen);
const dated = computed(() => placeable(props.network).dated);
const column = computed(() => (citations.settings.names ? columnFor(props.network.papers.map((paper) => paper.name)) : screen.tier === "narrow" ? COLUMN_NARROW : COLUMN));
const layout = computed(() => layoutOf(pane.width ? dated.value : [], pane, { column: column.value, fit: citations.settings.fit, stretch: citations.stretch }));
// What the canvas holds, which follows `layout` once the page has its size, and the pane it was drawn for.
const placed = shallowRef<Layout | null>(null);
let drawnFor = "";
let arrived = 0;

const label = computed(
  () => `The citation graph: ${dated.value.length} papers by year and by citations, and ${props.network.edges.length} links, each from the cited paper to the paper citing it. The Table lists the papers. Click a paper for its details.`,
);

// The paper under the pointer; an answer without it comes before the drawing that lets it go.
const told = computed(() => {
  const at = placed.value?.at[pointed.value ?? ""];
  const paper = props.network.papers.find((each) => each.id === pointed.value);
  return at && paper ? { paper, at } : null;
});

function measure(): void {
  const { clientWidth, clientHeight } = scroller.value!;
  // A pane behind a tab has no size, and the graph waits for its first.
  if (clientWidth !== 0) Object.assign(pane, { width: clientWidth, height: Math.max(clientHeight - YEARS, 0) });
}

function follow(): void {
  // The browser may tell of a scroll after the graph is gone.
  if (!cy) return;
  const { scrollLeft, scrollTop } = scroller.value!;
  cy.pan({ x: -scrollLeft, y: -scrollTop });
  citations.scrolled = { around: JSON.stringify(chosen.value), left: scrollLeft, top: scrollTop };
}

function scrollTo(left: number, top: number): void {
  Object.assign(scroller.value!, { scrollLeft: left, scrollTop: top });
  follow();
}

function show(id: string): void {
  const at = placed.value!.at[id];
  if (at) scrollTo(at.x - pane.width * 0.45, at.y < pane.height * 0.8 ? 0 : at.y - pane.height * 0.6);
}

// The paper nearest the middle of what is in view, which stays where it is when the graph is laid out again.
function nearest(before: Layout, after: Layout): string | null {
  const { scrollLeft, scrollTop } = scroller.value!;
  const middle = { x: scrollLeft + pane.width / 2, y: scrollTop + pane.height / 2 };
  const near = Object.entries(before.at)
    .map(([id, { x, y }]) => ({ id, across: Math.abs(x - middle.x), down: Math.abs(y - middle.y) }))
    .filter(({ id, across, down }) => after.at[id] && across <= pane.width / 2 && down <= pane.height / 2)
    .sort((a, b) => a.across + a.down - b.across - b.down);
  return near[0]?.id ?? null;
}

// A browser may scroll by whole pixels alone, and part of one would leave the paper under the popup.
const away = (by: number) => Math.sign(by) * Math.ceil(Math.abs(by));
// The counts cover the left of the pane too.
const beside = ({ x1, y1, x2, y2 }: Box) => ({ x1: x1 - COUNTS - EDGE, y1: y1 - EDGE, x2: x2 + EDGE, y2: y2 + EDGE });

const clear = useClearOfPopup(
  host,
  () => {
    const node = cy!.getElementById(nodeId(citations.settings.sel ?? ""));
    return node.empty() ? [] : [node.renderedBoundingBox(), node.renderedBoundingBox({ includeLabels: false })].map(beside);
  },
  (by) => {
    const [left, top] = [scroller.value!.scrollLeft + away(-by.x), scroller.value!.scrollTop + away(-by.y)];
    room.right = Math.max(room.right, left + pane.width - layout.value.width);
    room.bottom = Math.max(room.bottom, top + pane.height - layout.value.height);
    void nextTick(() => scroller.value && scrollTo(left, top));
  },
);

function mark(): void {
  cy!.batch(() => cy!.nodes().forEach((node) => void node.toggleClass("selected", node.data("paper") === citations.settings.sel)));
}

function draw(added: string | undefined): void {
  if (pane.width === 0) return;
  const [before, after] = [placed.value, layout.value];
  const names = citations.settings.names ? namesFor(props.network.papers, chosen.value, after) : new Map();
  const anchor = before && nearest(before, after);
  const from = anchor && before.at[anchor]!;
  cy!.resize();
  window.clearTimeout(arrived);
  cy!.elements().stop(true);
  cy!.batch(() => {
    cy!.elements().remove();
    cy!.add(elementsFor(props.network, after, names));
  });
  placed.value = after;
  const size = JSON.stringify(pane);
  const resized = drawnFor !== size;
  drawnFor = size;
  // The room itself brings a scroll bar, which takes from the pane.
  if (!resized) Object.assign(room, { right: 0, bottom: 0 });
  pointed.value = null;
  mark();
  if (added !== undefined) show(added);
  else if (from) scrollTo(scroller.value!.scrollLeft + after.at[anchor]!.x - from.x, scroller.value!.scrollTop + after.at[anchor]!.y - from.y);
  else if (citations.scrolled?.around === JSON.stringify(chosen.value)) scrollTo(citations.scrolled.left, citations.scrolled.top);
  else show(chosen.value[0]!);
  if (before && !resized && !reducedMotion()) glide(before, after);
  if (resized) clear();
}

// The links come back when the papers have arrived: their corners are of the places they end in.
function glide(before: Layout, after: Layout): void {
  const moved = cy!.nodes().filter((node) => {
    const [was, now] = [before.at[node.data("paper")], after.at[node.data("paper")]!];
    return was !== undefined && (was.x !== now.x || was.y !== now.y);
  });
  if (moved.empty()) return;
  cy!.edges().addClass("waiting");
  moved.forEach((node) => {
    node.position({ ...before.at[node.data("paper")]! });
    node.animate({ position: { ...after.at[node.data("paper")]! } }, { duration: GLIDE });
  });
  // On a slow machine the glide may not be over yet.
  arrived = window.setTimeout(() => {
    cy!.nodes().stop(true);
    cy!.nodes().forEach((node) => void node.position({ ...after.at[node.data("paper")]! }));
    cy!.edges().removeClass("waiting");
  }, GLIDE);
}

function stretchBy(by: number): void {
  citations.settings.fit = false;
  citations.stretch *= by;
}
const fitted = computed(() => citations.settings.fit);
const tallest = computed(() => !fitted.value && layout.value.height >= pane.height * MOST_PANES);
const shortest = computed(() => !fitted.value && layout.value.height <= pane.height);

function tapped(event: EventObject): void {
  // cytoscape cancels the mouse press that would bring the focus here, and Esc needs it.
  scroller.value!.focus({ preventScroll: true });
  pointed.value = null;
  press(event.target.data("paper"));
}

function listen(): void {
  cy!.on("tap", "node", tapped);
  cy!.on("tap", (event) => {
    if (event.target === cy) letGo();
  });
  cy!.on("mouseover", "node", (event) => (pointed.value = event.target.data("paper")));
  cy!.on("mouseout", "node", () => (pointed.value = null));
}

const painted = () => styleOf(readTokens(host.value!, TOKENS));
const observer = new ResizeObserver(measure);

onMounted(() => {
  measure();
  cy = cytoscape({
    container: host.value,
    style: painted(),
    userZoomingEnabled: false,
    userPanningEnabled: false,
    boxSelectionEnabled: false,
    autoungrabify: true,
  });
  listen();
  observer.observe(scroller.value!);
});

// After the drawing is made, above, and the popup that closed with the arrival has given the focus back.
onArrival(async () => {
  await nextTick();
  await nextTick();
  show(citations.settings.sel!);
  clear();
  focusShown(scroller.value!);
});

watch(
  [layout, () => props.network] as const,
  ([, network], [, before]) => draw(network.around!.chosen.find((id) => !before.around!.chosen.includes(id))),
  { flush: "post" },
);
watch(
  () => citations.settings.sel,
  () => {
    pointed.value = null;
    mark();
    if (citations.settings.sel === null) Object.assign(room, { right: 0, bottom: 0 });
    clear();
  },
  { flush: "post" },
);
watch(
  () => theme.dark,
  () => cy!.style(painted()),
);

onBeforeUnmount(() => {
  observer.disconnect();
  window.clearTimeout(arrived);
  // cytoscape tells of a resize 100 ms late, which may be after this.
  cy!.removeAllListeners();
  cy!.destroy();
  cy = null;
});
</script>

<template>
  <div class="relative flex min-h-0 w-full flex-col">
    <!-- cytoscape adds no <style> while this id exists; base.css holds the one rule it would add. -->
    <span id="__________cytoscape_stylesheet" hidden />
    <div class="flex shrink-0 items-end gap-1 pb-1">
      <span class="flex-1 text-xs" aria-hidden="true">Citations</span>
      <Button variant="outline" size="icon-sm" aria-label="Stretch the citation axis" title="Stretch the citation axis" :disabled="tallest" @click="stretchBy(1.5)">+</Button>
      <Button variant="outline" size="icon-sm" aria-label="Shrink the citation axis" title="Shrink the citation axis" :disabled="shortest" @click="stretchBy(1 / 1.5)">−</Button>
      <ToggleButton :pressed="fitted" @click="citations.settings.fit = !fitted">Fit</ToggleButton>
    </div>
    <div
      ref="scroller"
      data-citation-scroll
      data-view-focus
      role="img"
      tabindex="0"
      :aria-label="label"
      class="min-h-0 flex-1 overflow-auto [scrollbar-color:var(--scroll-thumb)_transparent] [scrollbar-gutter:stable] [scrollbar-width:thin]"
      @scroll.passive="follow"
      @keydown.esc="escaped"
    >
      <!-- The bands scroll and the axes stick; the canvas is no larger than the pane and is moved under them, since a
           browser limits how large one may be. -->
      <div class="relative grid" :style="{ width: `${layout.width + room.right}px`, gridTemplateRows: `${layout.height}px ${room.bottom}px ${YEARS}px` }">
        <svg :width="layout.width" :height="layout.height" class="col-start-1 row-start-1">
          <rect v-for="(band, index) in layout.bands" :key="band.year" :x="band.x" y="0" :width="band.width" :height="layout.height" :class="index % 2 ? 'fill-transparent' : 'fill-foreground/5'" />
          <line v-for="step in layout.steps" :key="step.count" :x1="COUNTS" :x2="layout.width" :y1="step.y" :y2="step.y" class="stroke-foreground/15" :stroke-dasharray="step.strong ? undefined : '2 4'" />
        </svg>
        <!-- cytoscape's own class sets another position on its container. -->
        <div class="sticky top-0 left-0 col-start-1 row-start-1 self-start justify-self-start">
          <div ref="host" data-citation-canvas @pointerenter.capture="findPointerAfresh(cy)" @pointerdown.capture="findPointerAfresh(cy)" :style="{ width: `${pane.width}px`, height: `${pane.height}px` }" />
        </div>
        <AxisCounts :layout="layout" :width="COUNTS" />
        <AxisYears :layout="layout" :left="COUNTS" />
        <CitationTip v-if="told" :network="network" :paper="told.paper" :at="told.at" :pane="pane" :scroller="scroller!" />
      </div>
    </div>
  </div>
</template>
