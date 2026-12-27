<script setup lang="ts">
import cytoscape, { type Core, type ElementDefinition, type EventObject, type LayoutOptions } from "cytoscape";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from "vue";

import type { DiscoverPath } from "@/api/generated/corpus/discover";
import { focusShown } from "@/corpus/shown";
import { useClearOfPopup } from "@/panes/popup";
import { useThemeStore } from "@/stores/theme";
import { useTopicsStore } from "@/stores/topics";

import { elementsFor, groupId, paperId, structureOf, topicId } from "./elements";
import { paletteOf, styleOf } from "./palette";
import { useShownTopic } from "./useShownTopic";

const topics = useTopicsStore();
const theme = useThemeStore();
const { marked, press, letGo, escaped, onArrival } = useShownTopic();
const host = useTemplateRef<HTMLElement>("host");
const hovered = ref<string | null>(null);
const FIT_MAX = 1.25;
let cy: Core | null = null;

const elements = computed(() => {
  const graph = topics.graph.value!;
  const answer = topics.answered.value;
  return elementsFor({
    graph,
    families: topics.settings.families,
    groups: topics.cut.value?.groups ?? graph.topics.map((topic) => ({ label: topic.label, members: [topic.label] })),
    expanded: topics.expanded,
    pins: topics.settings.pins,
    rings: topics.rings.value ?? [],
    open: topics.settings.open,
    bridges: topics.bridges.value,
    path: answer?.view === "path" ? (answer as DiscoverPath) : null,
    selected: topics.settings.sel,
    focus: hovered.value ?? topics.settings.sel,
  });
});

const closedGroupOf = (label: string) => elements.value.find((element) => (element.data.members as string[] | undefined)?.includes(label));

// The node the details are about; a topic of a closed group is behind that group's own node.
const chosen = computed(() => {
  if (topics.group !== null) return groupId(topics.group);
  if (topics.settings.paper !== null) return paperId(topics.settings.paper);
  const { sel } = topics.settings;
  if (sel === null) return "";
  return String(closedGroupOf(sel)?.data.id ?? topicId(sel));
});

const clear = useClearOfPopup(
  host,
  () => {
    const node = cy!.getElementById(chosen.value);
    return node.empty() ? [] : [node.renderedBoundingBox(), node.renderedBoundingBox({ includeLabels: false })];
  },
  (by) => cy!.panBy(by),
);

function layoutFor(): LayoutOptions {
  if (topics.settings.pins.length) {
    return { name: "concentric", concentric: (node) => -Number(node.data("ring") ?? 0), levelWidth: () => 1, minNodeSpacing: 90, animate: false };
  }
  return { name: "cose", animate: false, randomize: false, nodeDimensionsIncludeLabels: true };
}

function arrange(): void {
  cy!.layout({ name: "circle", animate: false }).run();
  cy!.layout(layoutFor()).run();
}

function draw(fit: boolean): void {
  cy!.elements().remove();
  cy!.add(elements.value);
  arrange();
  if (!fit) return;
  cy!.fit(undefined, 24);
  // A small graph fitted to a wide pane would draw its labels at poster size.
  if (cy!.zoom() > FIT_MAX) {
    cy!.zoom(FIT_MAX);
    cy!.center();
  }
}

function tapped(event: EventObject): void {
  // cytoscape cancels the mouse press that would bring the focus here, where closing the details gives it back.
  host.value!.focus({ preventScroll: true });
  left();
  const kind = event.target.data("kind");
  if (kind === "topic") press(event.target.data("label"));
  else if (kind === "group" || kind === "box") topics.selectGroup(event.target.data("group"));
  else if (kind === "paper") topics.selectPaper(event.target.data("label"));
}

function pointed(event: EventObject): void {
  host.value!.title = event.target.data("title") || event.target.data("label");
  if (event.target.data("kind") === "topic") hovered.value = event.target.data("label");
}

function left(): void {
  host.value!.removeAttribute("title");
  hovered.value = null;
}

// A change of marks alone restyles in place, so a click or a hover never lays the graph out again.
function redraw(next: ElementDefinition[], before: ElementDefinition[]): void {
  if (structureOf(next) === structureOf(before)) {
    for (const element of next) cy!.getElementById(String(element.data.id)).classes(String(element.classes));
    return;
  }
  draw(true);
  clear();
}

function saveViewport(): void {
  topics.viewport = { zoom: cy!.zoom(), pan: { ...cy!.pan() } };
}

onMounted(() => {
  cy = cytoscape({ container: host.value, style: styleOf(paletteOf(host.value!)), minZoom: 0.2, maxZoom: 4 });
  draw(topics.viewport === null);
  if (topics.viewport) cy.viewport(topics.viewport);
  cy.on("tap", "node", tapped);
  cy.on("tap", (event) => {
    if (event.target === cy) letGo();
  });
  cy.on("mouseover", "node", pointed);
  cy.on("mouseout", "node", left);
  cy.on("viewport", saveViewport);
});

// After the drawing is made, above; opening the group draws it again.
onArrival(async () => {
  const closed = closedGroupOf(marked.value!);
  if (closed) topics.expanded = [...topics.expanded, String(closed.data.group)];
  await nextTick();
  clear();
  focusShown(host.value!);
});

watch(elements, redraw);
watch(chosen, clear, { flush: "post" });
watch(
  () => theme.dark,
  () => cy!.style(styleOf(paletteOf(host.value!))),
);

onBeforeUnmount(() => {
  cy!.destroy();
  cy = null;
});
</script>

<template>
  <div class="relative h-full min-h-64 w-full">
    <!-- cytoscape adds no <style> while this id exists; base.css holds the one rule it would add. -->
    <span id="__________cytoscape_stylesheet" hidden />
    <div ref="host" data-topic-canvas data-view-focus role="img" tabindex="0" aria-label="The topic graph. The Table lists the same topics. Click a topic, a group or a paper for its details." class="h-full w-full" @keydown.esc="escaped" />
  </div>
</template>
