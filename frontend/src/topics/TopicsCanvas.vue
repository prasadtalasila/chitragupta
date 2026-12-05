<script setup lang="ts">
import cytoscape, { type Core, type ElementDefinition, type EventObject, type LayoutOptions } from "cytoscape";
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from "vue";
import { useRouter } from "vue-router";

import type { DiscoverPath } from "@/api/generated/corpus/discover";
import { useThemeStore } from "@/stores/theme";
import { useTopicsStore } from "@/stores/topics";

import { elementsFor, structureOf } from "./elements";
import { paletteOf, styleOf } from "./palette";

const emit = defineEmits<{ capped: [] }>();
const topics = useTopicsStore();
const theme = useThemeStore();
const router = useRouter();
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
  const kind = event.target.data("kind");
  if (kind === "topic") topics.select(event.target.data("label"));
  else if (kind === "group" || kind === "box") topics.selectGroup(event.target.data("group"));
  else if (kind === "paper") topics.selectPaper(event.target.data("label"));
}

function opened(event: EventObject): void {
  const kind = event.target.data("kind");
  if (kind === "group") topics.toggleExpanded(event.target.data("group"));
  else if (kind === "topic" && !topics.toggleOpen(event.target.data("label"))) emit("capped");
  else if (kind === "paper") void router.push(`/paper/${event.target.data("label")}`);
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
    if (event.target === cy) topics.select(null);
  });
  cy.on("dbltap", "node", opened);
  cy.on("mouseover", "node", pointed);
  cy.on("mouseout", "node", left);
  cy.on("viewport", saveViewport);
});

watch(elements, redraw);
watch(
  () => theme.mode,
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
    <div ref="host" data-topic-canvas role="img" tabindex="0" aria-label="The topic graph: click a topic to latch it, Esc lets go" class="h-full w-full" />
  </div>
</template>
