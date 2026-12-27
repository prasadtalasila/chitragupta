<script setup lang="ts">
import { computed, onMounted, onUpdated, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { step } from "@/lib/roving";

import { type CorpusView, entryOf, keptQuery, viewsOf } from "./views";

const ARROWS: Readonly<Record<string, string>> = { ArrowLeft: "ArrowUp", ArrowRight: "ArrowDown", Home: "Home", End: "End" };

const props = defineProps<{ current: CorpusView }>();
const route = useRoute();
const bar = ref<HTMLElement | null>(null);
const views = computed(() => viewsOf(entryOf(props.current)));
let focused = 0;

function links(): HTMLElement[] {
  return [...(bar.value?.querySelectorAll<HTMLElement>("a") ?? [])];
}

function roving(): void {
  const all = links();
  const open = all.findIndex((link) => link.getAttribute("aria-current") === "page");
  focused = Math.min(bar.value?.contains(document.activeElement) ? focused : open, all.length - 1);
  all.forEach((link, index) => (link.tabIndex = index === focused ? 0 : -1));
}

function onKeydown(event: KeyboardEvent): void {
  const all = links();
  const index = all.indexOf(event.target as HTMLElement);
  const next = index === -1 || !ARROWS[event.key] ? null : step(ARROWS[event.key]!, index, all.length);
  if (next === null) return;
  event.preventDefault();
  focused = next;
  roving();
  all[next]!.focus();
}

function onFocusin(event: FocusEvent): void {
  focused = links().indexOf(event.target as HTMLElement);
  roving();
}

onMounted(roving);
onUpdated(roving);
</script>

<template>
  <nav v-if="views.length > 1" ref="bar" aria-label="View" data-view-bar class="mb-2 flex shrink-0" @keydown="onKeydown" @focusin="onFocusin">
    <RouterLink
      v-for="(view, index) in views"
      :key="view.id"
      :to="{ path: view.path, query: keptQuery(current, view, route.query) }"
      :data-view-id="view.id"
      :aria-current="view.id === current.id ? 'page' : undefined"
      :class="cn(buttonVariants({ variant: view.id === current.id ? 'default' : 'outline' }), 'min-h-11 focus-visible:z-10', index > 0 && 'rounded-s-none border-s-0', index < views.length - 1 && 'rounded-e-none')"
    >
      {{ view.label }}
    </RouterLink>
  </nav>
</template>
