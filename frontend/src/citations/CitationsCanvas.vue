<script setup lang="ts">
import cytoscape, { type Core, type EventObject } from "cytoscape";
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, useTemplateRef, watch } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { focusShown } from "@/corpus/shown";
import { reducedMotion } from "@/lib/motion";
import { useClearOfPopup } from "@/panes/popup";
import { useCitationsStore } from "@/stores/citations";
import { useLayoutStore } from "@/stores/layout";
import { useThemeStore } from "@/stores/theme";
import { readTokens } from "@/topics/palette";

import { COUNTS, type Layout, layoutOf, MOST_PANES } from "./axes";
import AxisCounts from "./AxisCounts.vue";
import AxisYears from "./AxisYears.vue";
import { countOf, elementsFor, nodeId, placeable, yearOf } from "./elements";
import { columnFor, namesFor } from "./names";
import { styleOf, TOKENS } from "./palette";
import { useShownCitation } from "./useShownCitation";

// The strip the years stand in, its line included.
const YEARS = 26;
const COLUMN = 72;
const COLUMN_NARROW = 56;
const GLIDE = 300;
const TIP = 300;
const NUMBERS = new Intl.NumberFormat("en");

const props = defineProps<{ network: CitationsNetwork }>();
const citations = useCitationsStore();
const screen = useLayoutStore();
const theme = useThemeStore();
const { press, letGo, escaped, onArrival } = useShownCitation();
const scroller = useTemplateRef<HTMLElement>("scroller");
const host = useTemplateRef<HTMLElement>("host");
const pane = reactive({ width: 0, height: 0 });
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

const tip = computed(() => {
  const paper = props.network.papers.find((each) => each.id === pointed.value);
  const at = paper && placed.value?.at[paper.id];
  if (!at) return null;
  const count = countOf(paper);
  const year = yearOf(props.network, paper);
  const above = at.y - scroller.value!.scrollTop > pane.height / 2;
  return {
    name: paper.name,
    title: paper.title,
    facts: `${Object.hasOwn(props.network.around!.years, paper.id) ? `about ${year}, estimated` : year} · ${count === null ? "citations unknown" : `${NUMBERS.format(count)} citation${count === 1 ? "" : "s"}`}`,
    above,
    place: { left: `${Math.max(COUNTS, Math.min(at.x + 14, scroller.value!.scrollLeft + pane.width - TIP - 8))}px`, top: `${at.y + (above ? -12 : 12)}px`, width: `${TIP}px` },
  };
});

function measure(): void {
  const { clientWidth, clientHeight } = scroller.value!;
  // A pane behind a tab has no size, and the graph waits for its first.
  if (clientWidth !== 0) Object.assign(pane, { width: clientWidth, height: Math.max(clientHeight - YEARS, 0) });
}

function follow(): void {
  const { scrollLeft, scrollTop } = scroller.value!;
  cy!.pan({ x: -scrollLeft, y: -scrollTop });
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

const clear = useClearOfPopup(
  scroller,
  () => {
    const node = cy!.getElementById(nodeId(citations.settings.sel ?? ""));
    return node.empty() ? [] : [node.renderedBoundingBox(), node.renderedBoundingBox({ includeLabels: false })];
  },
  (by) => scrollTo(scroller.value!.scrollLeft - by.x, scroller.value!.scrollTop - by.y),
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
  pointed.value = null;
  mark();
  if (added !== undefined) show(added);
  else if (from) scrollTo(scroller.value!.scrollLeft + after.at[anchor]!.x - from.x, scroller.value!.scrollTop + after.at[anchor]!.y - from.y);
  else if (citations.scrolled?.around === JSON.stringify(chosen.value)) scrollTo(citations.scrolled.left, citations.scrolled.top);
  else show(chosen.value[0]!);
  if (before && !resized && !reducedMotion()) glide(before, after);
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
  arrived = window.setTimeout(() => cy!.edges().removeClass("waiting"), GLIDE);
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
      <div class="relative grid" :style="{ width: `${layout.width}px`, gridTemplateRows: `${layout.height}px ${YEARS}px` }">
        <svg :width="layout.width" :height="layout.height" class="col-start-1 row-start-1">
          <rect v-for="(band, index) in layout.bands" :key="band.year" :x="band.x" y="0" :width="band.width" :height="layout.height" :class="index % 2 ? 'fill-transparent' : 'fill-foreground/5'" />
          <line v-for="step in layout.steps" :key="step.count" :x1="COUNTS" :x2="layout.width" :y1="step.y" :y2="step.y" class="stroke-foreground/15" :stroke-dasharray="step.strong ? undefined : '2 4'" />
        </svg>
        <!-- cytoscape's own class sets another position on its container. -->
        <div class="sticky top-0 left-0 col-start-1 row-start-1 self-start justify-self-start">
          <div ref="host" data-citation-canvas :style="{ width: `${pane.width}px`, height: `${pane.height}px` }" />
        </div>
        <AxisCounts :layout="layout" :width="COUNTS" />
        <AxisYears :layout="layout" :left="COUNTS" />
        <div v-if="tip" data-citation-tip :class="['bg-background pointer-events-none absolute z-30 rounded-md border px-2.5 py-1.5 text-xs shadow-lg', tip.above ? '-translate-y-full' : '']" :style="tip.place">
          <p class="font-semibold break-words">{{ tip.name }}</p>
          <p v-if="tip.title">{{ tip.title }}</p>
          <p class="text-muted-foreground">{{ tip.facts }}</p>
        </div>
      </div>
    </div>
  </div>
</template>
