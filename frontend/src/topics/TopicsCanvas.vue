<script setup lang="ts">
import type { ElementDefinition, EventObject, LayoutOptions } from "cytoscape";
import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from "vue";

import type { DiscoverPath } from "@/api/generated/corpus/discover";
import { Button } from "@/components/ui/button";
import { focusShown } from "@/corpus/shown";
import { useGraph } from "@/graph/useGraph";
import { useClearOfPopup } from "@/panes/popup";
import { useTopicsStore } from "@/stores/topics";

import { circlesOf, type Link, linksDrawn, type Near } from "./circles";
import { aroundElements, CHOSEN, edgeId, groupedElements, groupId, radiusOf, structureOf, topicId } from "./elements";
import { TEXT, textAt, topicNames } from "./names";
import { paletteOf, styleOf } from "./palette";
import { useShownTopic } from "./useShownTopic";

const FIT_MAX = 1.25;
const STEP = 1.25;
const RING = 20;

const topics = useTopicsStore();
const { marked, press, letGo, escaped, onArrival } = useShownTopic();
const host = useTemplateRef<HTMLElement>("host");
const { core, boxesOf, empty, glide } = useGraph({
  host,
  focused: host,
  style: (on) => styleOf(paletteOf(on)),
  options: { minZoom: 0.1, maxZoom: 4 },
  pressable: "node, edge",
  press: pressed,
  letGo,
  point: pointed,
  leave: left,
});
// Whether the view is still the one fitted here, so that a pane of another size is fitted again.
let fitted = true;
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
  () => boxesOf(String(shown.value)),
  (by) => core()!.panBy(by),
);

function fit(): void {
  // A pane behind a tab has no size, and is fitted when it gets one.
  if (core()!.width() === 0 || core()!.elements().empty()) return;
  core()!.fit(undefined, 24);
  // A small graph fitted to a wide pane would draw its labels at poster size.
  if (core()!.zoom() > FIT_MAX) {
    core()!.zoom(FIT_MAX);
    core()!.center();
  }
  fitted = true;
  text.value = topics.settings.grouped ? TEXT : textAt(core()!.zoom());
}

function zoomBy(by: number): void {
  core()!.zoom({ level: core()!.zoom() * by, renderedPosition: { x: core()!.width() / 2, y: core()!.height() / 2 } });
  fitted = false;
}

// Wide enough for the groups' boxes, which are longer than they are high.
function ringPlace(index: number, count: number): { x: number; y: number } {
  const angle = (2 * Math.PI * index) / count - Math.PI / 2;
  return { x: (90 + 22 * count) * Math.cos(angle), y: (40 + 16 * count) * Math.sin(angle) };
}

function draw(): void {
  // A pane behind a tab cannot fit it now, and is to do so when it shows again.
  fitted = true;
  const before = empty();
  core()!.add(elements.value);
  if (topics.settings.grouped) {
    core()!.nodes().positions((_, index) => ringPlace(index, core()!.nodes().length));
    // Closed groups, being few, are read best where their links cross the middle.
    if (core()!.nodes(".group").length < core()!.nodes().length || core()!.nodes().length > RING) core()!.layout({ name: "cose", animate: false, randomize: false, nodeDimensionsIncludeLabels: true, nodeRepulsion: () => 60_000, idealEdgeLength: () => 90 } as LayoutOptions).run();
  }
  fit();
  if (topics.settings.grouped) return;
  glide(before, () => {
    // The pane may have changed its size on the way.
    if (!fitted) return;
    fit();
    clear();
  });
}

// A change of marks or names alone restyles in place, so a click never moves the graph.
function redraw(next: ElementDefinition[], before: ElementDefinition[]): void {
  if (structureOf(next) !== structureOf(before)) {
    draw();
    clear();
    return;
  }
  core()!.batch(() => {
    for (const { group, data, classes } of next) {
      const element = core()!.getElementById(String(data.id));
      if (group === "nodes") element.data({ label: data.label, text: data.text });
      element.classes(String(classes));
    }
  });
}

function left(): void {
  host.value!.removeAttribute("title");
  core()!.nodes(".pointed").removeClass("pointed");
}

function pressed(event: EventObject): void {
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
  core()!.on("viewport", () => (topics.viewport = { of: structureOf(elements.value), zoom: core()!.zoom(), pan: { ...core()!.pan() } }));
  core()!.on("dragpan scrollzoom pinchzoom", () => (fitted = false));
  core()!.on("resize", () => {
    if (!fitted) return;
    fit();
    clear();
  });
}

onMounted(() => {
  const before = topics.viewport;
  draw();
  if (before?.of === structureOf(elements.value)) {
    core()!.viewport({ zoom: before.zoom, pan: before.pan });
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
    <div ref="host" data-topic-canvas data-view-focus role="img" tabindex="0" :aria-label="label" class="min-h-64 w-full flex-1" @keydown.esc="escaped" />
  </div>
</template>
