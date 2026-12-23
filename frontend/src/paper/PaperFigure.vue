<script setup lang="ts">
import { computed, inject, onMounted, ref } from "vue";

import { Refusal } from "@/api/client";
import type { FigureRecord } from "@/api/generated/draft/figures";
import { getPaperFigure } from "@/api/paperFigure";

import { IMAGES, sizeOf } from "./figures";

const props = defineProps<{ citekey: string; figure: FigureRecord }>();
const images = inject(IMAGES)!;
const url = ref<string | null>(null);
const problem = ref(props.figure.image === null ? "No image was kept for this figure." : null);
const page = computed(() => (props.figure.page === null ? null : `Page ${props.figure.page}`));
const alt = computed(() => props.figure.caption ?? (props.figure.page === null ? "Figure" : `Figure on page ${props.figure.page}`));
// Held before the image arrives, so the passages below it do not move.
const box = computed(() => {
  const size = sizeOf(props.figure);
  return size && { width: `${size.width}px`, aspectRatio: `${size.width} / ${size.height}` };
});

onMounted(async () => {
  const name = props.figure.image;
  if (name === null) return;
  const held = images.value;
  try {
    if (!held.has(name)) held.set(name, getPaperFigure(props.citekey, name));
    url.value = await held.get(name)!;
  } catch (error) {
    held.delete(name);
    problem.value = error instanceof Refusal && error.refusal?.reason === "not_found" ? "The image file is missing." : "The image could not load.";
  }
});
</script>

<!-- A reading aid: a click on it never selects the passage it sits in, so it cannot be picked. -->
<template>
  <figure data-figure class="my-3 max-w-(--reader-measure)" @click.stop>
    <p v-if="problem" class="text-muted-foreground rounded-md border p-2 text-xs">{{ problem }}</p>
    <div v-else class="max-w-full" :style="box ?? undefined">
      <img v-if="url" :src="url" :alt="alt" class="h-auto max-w-full rounded-xs bg-white" :class="box && 'w-full'">
    </div>
    <figcaption class="text-muted-foreground mt-1 text-xs wrap-anywhere">
      <template v-if="figure.caption">{{ figure.caption }}</template>
      <template v-if="figure.caption && page"> · </template>
      <template v-if="page">{{ page }}</template>
    </figcaption>
  </figure>
</template>
