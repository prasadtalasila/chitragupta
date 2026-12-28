<script setup lang="ts">
import { computed, ref } from "vue";

import type { Point } from "@/api/skeleton";
import { Button } from "@/components/ui/button";
import { usePointsStore } from "@/stores/points";
import StageChip from "@/workspace/StageChip.vue";

import { pointsIn, wordsOf } from "./rows";
import { SAVE_FIRST, useExpand } from "./useExpand";

// `expect`: the fingerprint of the saved text shown below, empty until it has loaded.
const props = defineProps<{ draft: string; dirty: boolean; expect: string }>();
const emit = defineEmits<{ kept: [] }>();
const store = usePointsStore();
const load = computed(() => store.of(props.draft));
const left = computed(() => store.toSettle(props.draft));
const { busy, problem, expand } = useExpand({ draft: () => props.draft, expect: () => props.expect, unsaved: () => props.dirty, kept: () => emit("kept") });

type Listed = "cut" | "moved" | "new";
const open = ref<Listed | null>(null);
const changes = computed(() => {
  const read = load.value.points;
  if (!read) return [];
  const { cut, moved, new: added } = read;
  const found: { name: Listed; points: Point[] }[] = [
    { name: "cut", points: cut },
    { name: "moved", points: moved.map(({ now }) => now) },
    { name: "new", points: added },
  ];
  return found.filter(({ points }) => points.length);
});
const listed = computed(() => changes.value.find(({ name }) => name === open.value)?.points ?? []);
</script>

<template>
  <section data-skeleton-strip aria-label="Skeleton" class="bg-skeleton/40 flex shrink-0 flex-col gap-2 rounded-md border p-2 text-sm">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
      <StageChip stage="skeleton" />
      <p v-if="load.points" data-skeleton-counts class="flex flex-wrap items-center gap-x-1.5">
        <span><strong class="font-semibold">{{ pointsIn(load.points) }}</strong> {{ pointsIn(load.points) === 1 ? "point" : "points" }}</span>
        <template v-for="{ name, points } in changes" :key="name">
          <span aria-hidden="true">·</span>
          <button type="button" :data-count="name" :aria-expanded="open === name" class="underline underline-offset-2" @click="open = open === name ? null : name">{{ points.length }} {{ name }}</button>
        </template>
        <strong v-if="left" data-to-settle class="text-rejected-foreground ms-1.5 font-semibold">{{ left }} to settle</strong>
      </p>
      <p v-else-if="!load.problem" role="status">Reading the points…</p>
      <div class="has-[[open]]:order-last has-[[open]]:basis-full"><slot /></div>
      <span class="ms-auto flex flex-wrap items-center justify-end gap-2">
        <span v-if="dirty" id="expand-waits" class="text-xs">{{ SAVE_FIRST }}</span>
        <Button size="sm" data-expand :disabled="dirty || busy || !expect" :aria-busy="busy || undefined" :aria-describedby="dirty ? 'expand-waits' : undefined" @click="expand">Expand to a full draft</Button>
      </span>
    </div>
    <ul v-if="listed.length" data-changed-points class="flex max-h-40 flex-col gap-1 overflow-y-auto border-t pt-2">
      <li v-for="point in listed" :key="`${point.section}:${point.line}`">{{ wordsOf(point) }}<span v-if="point.section" > · {{ point.section }}</span></li>
    </ul>
    <p v-if="load.problem" role="alert" class="text-destructive">{{ load.problem }}</p>
    <p v-if="problem" role="alert" data-expand-problem class="text-destructive">{{ problem }}</p>
  </section>
</template>
