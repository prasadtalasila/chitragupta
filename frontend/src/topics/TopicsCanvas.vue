<script setup lang="ts">
import cytoscape, { type Core, type ElementDefinition, type EventObject, type LayoutOptions } from "cytoscape";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from "vue";

import type { DiscoverPath } from "@/api/generated/corpus/discover";
import { Button } from "@/components/ui/button";
import { focusShown } from "@/corpus/shown";
import { findPointerAfresh } from "@/graph/pointer";
import { reducedMotion } from "@/lib/motion";
import { useClearOfPopup } from "@/panes/popup";
import { useThemeStore } from "@/stores/theme";
import { useTopicsStore } from "@/stores/topics";

import { circlesOf, type Link, linksDrawn, type Near } from "./circles";
import { aroundElements, CHOSEN, edgeId, groupedElements, groupId, radiusOf, structureOf, topicId } from "./elements";
import { TEXT, textAt, topicNames } from "./names";
import { paletteOf, styleOf } from "./palette";
import { useShownTopic } from "./useShownTopic";

const FIT_MAX = 1.25;
const STEP = 1.25;
const GLIDE = 300;
const RING = 20;

const topics = useTopicsStore();
const theme = useThemeStore();
const { marked, press, letGo, escaped, onArrival } = useShownTopic();
const host = useTemplateRef<HTMLElement>("host");
let cy: Core | null = null;
// Whether the view is still the one fitted here, so that a pane of another size is fitted again.
let fitted = true;
let arrived = 0;
const text = ref(TEXT);

const graph = computed(() => topics.whole.value!);
const path = computed(() => (topics.answered.value?.view === "path" ? (topics.answered.value as DiscoverPath) : null));

// A path runs over every topic, so one asked for between two chosen topics may pass through others: those join in.
const near = computed<(Near & { radius: number })[]>(() => {
  const papers = new Map(graph.value.topics.map((topic) => [topic.label, topic.members.length]));
  const found = topics.around.value!.topics.filter(({ label }) => papers.has(label));
  const drawn = new Set(found.map(({ label }) => label));
  const passed = [...new Set(path.value?.hops.flatMap((hop) => [hop.a, hop.b]))].filter((label) => papers.has(label) && !drawn.has(label));
  return [...found.map(({ label, step }) => ({ label, step })), ...passed.map((label) => ({ label, step: 2 }))].map((one) => ({ ...one, radius: one.step ? radiusOf(papers.get(one.label)!) : CHOSEN }));
});
const links = computed<Link[]>(() => {
  const drawn = linksDrawn(graph.value, near.value, topics.settings.families);
  const known = new Set(drawn.map(({ family, a, b }) => edgeId(family, a, b)));
  const walked = (path.value?.hops ?? []).map(({ a, b, family }) => ({ a, b, family: family as Link["family"] }));
  return [...drawn, ...walked.filter(({ family, a, b }) => !known.has(edgeId(family, a, b)))];
});
const chosen = computed(() => near.value.filter(({ step }) => step === 0).map(({ label }) => label));
// Laid out again only when the topics or their links change: a mark or a name moves nothing.
const places = computed(() => circlesOf(near.value, links.value, chosen.value));

const elements = computed<ElementDefinition[]>(() => {
  const { selected, link } = { selected: topics.settings.sel, link: topics.settings.link };
  if (topics.settings.grouped) {
    const groups = topics.cut.value?.groups ?? topics.graph.value!.topics.map((topic) => ({ label: topic.label, members: [topic.label] }));
    return groupedElements({ graph: topics.graph.value!, families: topics.settings.families, groups, opened: topics.settings.opened, named: topics.settings.names, selected, link });
  }
  const names = topics.settings.names ? topicNames(near.value, places.value, text.value) : new Map();
  return aroundElements({ graph: graph.value, near: near.value, links: links.value, places: places.value, text: text.value, names, path: path.value, selected, link });
});

const label = computed(() => {
  const what = topics.settings.grouped ? "The groups of the topic graph" : `The topic graph around ${chosen.value.join(" and ")}: ${near.value.length} topics`;
  return `${what}. The Table lists the same topics. Click a topic, a link or a group for its details.`;
});

const closedGroupOf = (topic: string) => elements.value.find((element) => (element.data.members as string[] | undefined)?.includes(topic));

// What the details are about; a topic of a closed group is behind that group's own node.
const shown = computed(() => {
  if (topics.group !== null) return groupId(topics.group);
  const { sel, link } = topics.settings;
  if (link !== null) return elements.value.find((element) => String(element.classes).includes("selected"))?.data.id ?? "";
  return sel === null ? "" : String(closedGroupOf(sel)?.data.id ?? topicId(sel));
});

const clear = useClearOfPopup(
  host,
  () => {
    const found = cy!.getElementById(String(shown.value));
    return found.empty() ? [] : [found.renderedBoundingBox(), found.renderedBoundingBox({ includeLabels: false })];
  },
  (by) => cy!.panBy(by),
);

function fit(): void {
  // A pane behind a tab has no size, and is fitted when it gets one.
  if (cy!.width() === 0 || cy!.elements().empty()) return;
  cy!.fit(undefined, 24);
  // A small graph fitted to a wide pane would draw its labels at poster size.
  if (cy!.zoom() > FIT_MAX) {
    cy!.zoom(FIT_MAX);
    cy!.center();
  }
  fitted = true;
  text.value = topics.settings.grouped ? TEXT : textAt(cy!.zoom());
}

function zoomBy(by: number): void {
  cy!.zoom({ level: cy!.zoom() * by, renderedPosition: { x: cy!.width() / 2, y: cy!.height() / 2 } });
  fitted = false;
}

function glide(before: ReadonlyMap<string, { x: number; y: number }>): void {
  const ends = new Map(cy!.nodes().map((node) => [node.id(), { ...node.position() }]));
  cy!.nodes().forEach((node) => {
    const [was, now] = [before.get(node.id()), ends.get(node.id())!];
    if (!was || (was.x === now.x && was.y === now.y)) return;
    node.position({ ...was });
    node.animate({ position: { ...now } }, { duration: GLIDE });
  });
  // On a slow machine the glide may not be over, and the pane may have changed its size on the way.
  arrived = window.setTimeout(() => {
    cy!.nodes().stop(true);
    for (const [id, end] of ends) cy!.getElementById(id).position(end);
    if (!fitted) return;
    fit();
    clear();
  }, GLIDE);
}

// Wide enough for the groups' boxes, which are longer than they are high.
function ringPlace(index: number, count: number): { x: number; y: number } {
  const angle = (2 * Math.PI * index) / count - Math.PI / 2;
  return { x: (90 + 22 * count) * Math.cos(angle), y: (40 + 16 * count) * Math.sin(angle) };
}

function draw(): void {
  window.clearTimeout(arrived);
  cy!.elements().stop(true, true);
  const before = new Map(cy!.nodes().map((node) => [node.id(), { ...node.position() }]));
  cy!.elements().remove();
  cy!.add(elements.value);
  if (topics.settings.grouped) {
    cy!.nodes().positions((_, index) => ringPlace(index, cy!.nodes().length));
    // Closed groups, being few, are read best where their links cross the middle.
    if (cy!.nodes(".group").length < cy!.nodes().length || cy!.nodes().length > RING) cy!.layout({ name: "cose", animate: false, randomize: false, nodeDimensionsIncludeLabels: true, nodeRepulsion: () => 60_000, idealEdgeLength: () => 90 } as LayoutOptions).run();
  }
  fit();
  if (!topics.settings.grouped && !reducedMotion()) glide(before);
}

// A change of marks or names alone restyles in place, so a click never moves the graph.
function redraw(next: ElementDefinition[], before: ElementDefinition[]): void {
  if (structureOf(next) !== structureOf(before)) {
    draw();
    clear();
    return;
  }
  cy!.batch(() => {
    for (const { group, data, classes } of next) {
      const element = cy!.getElementById(String(data.id));
      if (group === "nodes") element.data({ label: data.label, text: data.text });
      element.classes(String(classes));
    }
  });
}

function left(): void {
  host.value!.removeAttribute("title");
  cy!.nodes(".pointed").removeClass("pointed");
}

function tapped(event: EventObject): void {
  // cytoscape cancels the mouse press that would bring the focus here, where closing the details gives it back.
  host.value!.focus({ preventScroll: true });
  left();
  const { kind, name, group, a, b } = event.target.data();
  if (kind === "topic") press(name);
  else if (kind === "link") topics.chooseLink(a, b);
  else if (kind === "group" || kind === "box") topics.selectGroup(group);
}

function pointed(event: EventObject): void {
  const { kind, name, group, papers } = event.target.data();
  if (kind !== "topic") {
    host.value!.title = group;
    return;
  }
  host.value!.title = `${name}: ${papers} paper${papers === 1 ? "" : "s"}`;
  event.target.addClass("pointed");
}

function listen(): void {
  cy!.on("tap", "node, edge", tapped);
  cy!.on("tap", (event) => {
    if (event.target === cy) letGo();
  });
  cy!.on("mouseover", "node", pointed);
  cy!.on("mouseout", "node", left);
  cy!.on("viewport", () => (topics.viewport = { of: structureOf(elements.value), zoom: cy!.zoom(), pan: { ...cy!.pan() } }));
  cy!.on("dragpan scrollzoom pinchzoom", () => (fitted = false));
  cy!.on("resize", () => {
    if (!fitted) return;
    fit();
    clear();
  });
}

onMounted(() => {
  cy = cytoscape({ container: host.value, style: styleOf(paletteOf(host.value!)), minZoom: 0.1, maxZoom: 4, autoungrabify: true });
  const before = topics.viewport;
  draw();
  if (before?.of === structureOf(elements.value)) {
    cy.viewport({ zoom: before.zoom, pan: before.pan });
    fitted = false;
  }
  listen();
});

// After the drawing is made, above; opening the group draws it again.
onArrival(async () => {
  const closed = closedGroupOf(marked.value!);
  if (closed && topics.settings.opened !== "all") topics.settings.opened = [...topics.settings.opened, String(closed.data.group)];
  await nextTick();
  await nextTick();
  clear();
  focusShown(host.value!);
});

watch(elements, redraw);
watch(shown, clear, { flush: "post" });
watch(
  () => theme.dark,
  () => cy!.style(styleOf(paletteOf(host.value!))),
);

onBeforeUnmount(() => {
  // cytoscape tells of a resize 100 ms late, which may be after this.
  window.clearTimeout(arrived);
  cy!.removeAllListeners();
  cy!.destroy();
  cy = null;
});
</script>

<template>
  <div class="relative flex min-h-0 w-full flex-col">
    <!-- cytoscape adds no <style> while this id exists; base.css holds the one rule it would add. -->
    <span id="__________cytoscape_stylesheet" hidden />
    <div class="flex shrink-0 justify-end gap-1 pb-1">
      <Button variant="outline" size="icon-sm" aria-label="Zoom in" title="Zoom in" @click="zoomBy(STEP)">+</Button>
      <Button variant="outline" size="icon-sm" aria-label="Zoom out" title="Zoom out" @click="zoomBy(1 / STEP)">−</Button>
      <Button variant="outline" size="sm" @click="fit">Fit</Button>
    </div>
    <div ref="host" data-topic-canvas data-view-focus role="img" tabindex="0" :aria-label="label" class="min-h-64 w-full flex-1" @keydown.esc="escaped" @pointerenter.capture="findPointerAfresh(cy)" @pointerdown.capture="findPointerAfresh(cy)" />
  </div>
</template>
