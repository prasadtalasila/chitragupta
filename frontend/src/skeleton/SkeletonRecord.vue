<script setup lang="ts">
import { computed, ref } from "vue";

import { writeProblem } from "@/api/problems";
import type { Point, Points } from "@/api/skeleton";
import { confirmThen } from "@/authored/confirm";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { usePointsStore } from "@/stores/points";
import { dayOf } from "@/versions/format";
import DraftDocument from "@/workspace/DraftDocument.vue";
import HeldNote from "@/workspace/HeldNote.vue";
import { useHold } from "@/workspace/hold";
import StageChip from "@/workspace/StageChip.vue";

import { wordsOf } from "./rows";
import { useExpand } from "./useExpand";

// The author's version, read from its snapshot and never edited here. `expanding`: the draft file is being
// overwritten, so it is not shown beside this, and the request can be asked for again.
const props = defineProps<{ draft: string; expanding: boolean }>();
const emit = defineEmits<{ changed: [] }>();
const store = usePointsStore();
const load = computed(() => store.of(props.draft));
const beside = ref(false);
const hold = useHold(() => props.draft);
const refused = ref<string | null>(null);

async function expect(): Promise<string> {
  const { getDraftText } = await import("@/api/draftText");
  return (await getDraftText(props.draft)).expect;
}
const { busy, problem, expand } = useExpand({ draft: () => props.draft, expect, unsaved: () => false, kept: () => undefined });

function sectionsOf({ entries, cut }: Points) {
  const shown = entries.filter(({ kind }) => !["serves", "not_grounded", "unused_pick"].includes(kind));
  const names = [...new Set([...shown, ...cut].map(({ section }) => section))];
  return names.map((name) => ({ name, points: shown.filter(({ section }) => section === name), cut: cut.filter(({ section }) => section === name) }));
}

const cited = ({ citekeys, uncited }: Point) => citekeys.join(", ") || (uncited ? "uncited" : "");

async function rollBack(): Promise<void> {
  refused.value = null;
  try {
    const body = { draft: props.draft, version: load.value.points!.read_from };
    if (await confirmThen("/api/draft/dossier/rollback/force", body, { action: "Roll back" })) emit("changed");
  } catch (error) {
    refused.value = writeProblem(error);
  }
}
</script>

<template>
  <div data-skeleton-record class="flex h-full min-h-0 flex-col gap-3">
    <div class="bg-skeleton/40 flex shrink-0 flex-wrap items-center gap-x-3 gap-y-2 rounded-md border p-2 text-sm">
      <StageChip stage="skeleton" />
      <p v-if="load.points">
        {{ load.points.approved ? `As you approved it on ${dayOf(load.points.approved)}.` : "As you approved it." }} Read only.
        <template v-if="expanding">The full draft is being written from it.</template>
      </p>
      <p v-else-if="!load.problem" role="status">Reading the points…</p>
      <span class="ms-auto flex flex-wrap gap-2">
        <Button size="sm" variant="outline" data-record-rollback :disabled="!load.points?.read_from" @click="rollBack">Roll back to it…</Button>
        <Button v-if="expanding" size="sm" variant="outline" data-ask-again :disabled="busy" @click="expand">Ask for the expansion again</Button>
        <ToggleButton v-else data-beside :pressed="beside" @click="beside = !beside">Show beside the draft</ToggleButton>
      </span>
    </div>
    <p v-if="refused || problem || load.problem" role="alert" class="text-destructive text-sm">{{ refused || problem || load.problem }}</p>
    <div class="grid min-h-0 flex-1 gap-3" :class="beside && '@3xl:grid-cols-2'">
      <div v-if="load.points" data-record-points class="flex min-h-0 flex-col gap-4 overflow-y-auto text-sm">
        <section v-for="{ name, points, cut } in sectionsOf(load.points)" :key="name" class="flex flex-col gap-2">
          <h3 v-if="name" class="text-base font-semibold">{{ name }}</h3>
          <ul v-if="points.length" class="flex flex-col gap-2">
            <li v-for="point in points" :key="point.line" class="border-skeleton-foreground border-s-4 ps-3">
              <p class="font-semibold">{{ wordsOf(point) }}</p>
              <p v-if="cited(point)" class="text-muted-foreground text-xs">{{ cited(point) }}</p>
            </li>
          </ul>
          <p v-for="point in cut" :key="point.line" data-cut-point class="text-muted-foreground">Cut: “{{ wordsOf(point) }}”</p>
        </section>
      </div>
      <div v-if="beside" class="flex min-h-64 flex-col gap-2">
        <HeldNote v-if="hold.held.value" :draft="draft" />
        <DraftDocument :draft="draft" mode="read" read-only class="min-h-0 flex-1" />
      </div>
    </div>
  </div>
</template>
