<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import BookResult from "./BookResult.vue";
import {
  agendaWord,
  type ChapterLine,
  chapterWord,
  chapterGroups,
  count,
  type Filter,
  FILTERS,
  gateWord,
  label,
  nextLine,
  PRIMARY,
  ready,
  shown,
  STATE_WORDS,
} from "./chapters";
import ChapterMenu, { type MenuItem } from "./ChapterMenu.vue";
import { bookStageUrl } from "./stageUrl";
import { useChapters } from "./useChapters";

const ChapterOverlay = defineAsyncComponent(() => import("./ChapterOverlay.vue"));

const props = defineProps<{ pipeline: SpecPipelinePayload; book: string; selected: string | null }>();
const steps = useStepsStore();
const layout = useLayoutStore();
const landing = useLandingStore();
const chapters = useChapters(() => props.book);
const filter = ref<Filter>("all");
const picked = ref<string[]>([]);
const overlay = ref<ChapterLine | null>(null);

const groups = computed(() => chapterGroups(props.pipeline));
const lines = computed(() => groups.value.flatMap((group) => group.chapters));
const next = computed(() => nextLine(groups.value));
const wide = computed(() => layout.tier !== "narrow");
const chosen = computed(() => lines.value.filter((line) => picked.value.includes(line.id)));
const acceptable = computed(() => chosen.value.filter((line) => line.state === "drafted" || line.state === "stale"));
const visible = computed(() => groups.value.map((group) => ({ ...group, shown: group.chapters.filter((line) => shown(line, filter.value)) })).filter((group) => group.shown.length));
const everyShown = computed(() => visible.value.flatMap((group) => group.shown));

function entry(line: ChapterLine) {
  return steps.drafts[line.draft]?.entry ?? null;
}

function readyIn(chosenLines: ChapterLine[]): ChapterLine[] {
  return chosenLines.filter((line) => ready(line, entry(line)));
}

function toggle(id: string): void {
  picked.value = picked.value.includes(id) ? picked.value.filter((found) => found !== id) : [...picked.value, id];
}

function toggleAll(): void {
  const ids = everyShown.value.map((line) => line.id);
  picked.value = ids.every((id) => picked.value.includes(id)) ? picked.value.filter((id) => !ids.includes(id)) : [...new Set([...picked.value, ...ids])];
}

function review(line: ChapterLine): void {
  if (line.state === "unwritten") void chapters.write(line);
  else overlay.value = line;
}

function primary(line: ChapterLine): void {
  const asked = PRIMARY[line.state];
  if (asked === "Open") overlay.value = line;
  else if (asked === "Write…") void chapters.write(line);
  else void chapters.accept(line);
}

function menu(line: ChapterLine, item: MenuItem): void {
  const run: Record<MenuItem, () => unknown> = {
    rendered: () => (overlay.value = line),
    edit: () => chapters.open(line, { mode: "edit" }),
    changes: () => chapters.open(line, { step: "versions", diff: "latest" }),
    contract: () => chapters.contract(line),
    gate: () => chapters.gated(`Citations: ${label(line)}`, [line]),
    agenda: () => chapters.agendas(`Agenda: ${label(line)}`, [line]),
    render: () => chapters.open(line, { step: "render" }),
    copy: () => chapters.open(line),
    dossier: () => chapters.open(line, {}, "dossier"),
  };
  void run[item]();
}

function fromOverlay(then: (line: ChapterLine) => unknown): void {
  const line = overlay.value!;
  overlay.value = null;
  void then(line);
}

// A chapter with no dossier has no draft page to link to.
function linkOf(line: ChapterLine): string | null {
  const key = keyOf(line.draft, landing.dossiers);
  return key === null ? null : draftUrl(key);
}

onMounted(() => void landing.ensure());

watch(
  lines,
  (found) => {
    for (const line of found) if (line.state !== "unwritten") void steps.refresh(line.draft);
  },
  { immediate: true },
);
</script>

<template>
  <div class="flex flex-col gap-3 text-sm" data-chapters>
    <section v-if="next" aria-label="Next" class="flex flex-wrap items-center gap-3 rounded-md border p-3" data-next>
      <p class="min-w-0 flex-1">
        <strong>Next:</strong> {{ chapterWord(count(groups, "needs")) }} {{ count(groups, "needs") === 1 ? "waits" : "wait" }} for you. Start with {{ label(next) }}, {{ STATE_WORDS[next.state] }}.
      </p>
      <Button class="min-h-11" data-next-go @click="review(next)">{{ next.state === "unwritten" ? `Write chapter ${next.number}…` : `Review chapter ${next.number} ▸` }}</Button>
    </section>
    <section v-else aria-label="Next" class="flex flex-wrap items-center gap-3 rounded-md border p-3" data-next>
      <p class="flex-1"><strong>Next:</strong> every chapter is accepted. Assemble the book.</p>
      <Button as-child class="min-h-11"><RouterLink :to="bookStageUrl('assemble', book)">Assemble ▸</RouterLink></Button>
    </section>
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div role="group" aria-label="Show chapters" class="flex flex-wrap gap-1">
        <ToggleButton v-for="found in FILTERS" :key="found.id" class="min-h-11" :pressed="filter === found.id" :data-filter="found.id" @click="filter = found.id">
          {{ found.label }} {{ count(groups, found.id) }}
        </ToggleButton>
      </div>
      <div role="group" aria-label="The whole book" class="flex flex-wrap gap-1">
        <Button size="sm" variant="outline" class="min-h-11" data-book-gate :aria-busy="chapters.busy.value || undefined" @click="chapters.gated('Citations: all chapters', lines)">Check all citations</Button>
        <Button size="sm" variant="outline" class="min-h-11" data-book-agenda @click="chapters.agendas('Agenda: all chapters', lines)">Agenda all</Button>
        <Button as-child size="sm" variant="outline" class="min-h-11"><RouterLink :to="bookStageUrl('outline', book)">Outline ▸</RouterLink></Button>
      </div>
    </div>
    <div v-if="chosen.length" role="group" aria-label="Selected chapters" class="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2" data-bulk>
      <p>{{ chosen.length }} selected</p>
      <div class="flex flex-wrap gap-1">
        <Button size="sm" variant="outline" class="min-h-11" data-bulk-gate @click="chapters.gated('Citations: selected chapters', chosen)">Check citations</Button>
        <Button size="sm" variant="outline" class="min-h-11" data-bulk-agenda @click="chapters.agendas('Agenda: selected chapters', chosen)">Agenda</Button>
        <Button size="sm" class="min-h-11" data-bulk-accept :disabled="!acceptable.length" @click="chapters.acceptMany(acceptable)">Accept selected{{ acceptable.length ? ` (${acceptable.length})` : "" }}</Button>
      </div>
    </div>
    <div class="overflow-x-auto" tabindex="0" role="region" aria-label="Chapters table">
      <table class="w-full border-collapse text-start">
        <caption class="sr-only">Chapters by part</caption>
        <thead>
          <tr class="text-muted-foreground text-xs">
            <th scope="col" class="w-11"><label class="flex size-11 cursor-pointer items-center justify-center"><input type="checkbox" class="size-5" aria-label="Select every chapter shown" :checked="everyShown.length > 0 && everyShown.every((line) => picked.includes(line.id))" @change="toggleAll" /></label></th>
            <th scope="col" class="px-1 text-start">#</th>
            <th scope="col" class="px-1 text-start">Chapter</th>
            <th scope="col" class="px-1 text-start">State</th>
            <th v-if="wide" scope="col" class="px-1 text-start">Citations</th>
            <th v-if="wide" scope="col" class="px-1 text-start">Agenda</th>
            <th scope="col" class="px-1 text-start">Action</th>
            <th scope="col" class="w-11"><span class="sr-only">More</span></th>
          </tr>
        </thead>
        <tbody v-for="group in visible" :key="group.id" :data-part="group.id">
          <tr class="bg-muted/50">
            <th scope="rowgroup" :colspan="wide ? 5 : 3" class="px-2 py-2 text-start font-semibold">
              {{ group.title }} <span class="text-muted-foreground text-xs font-normal">{{ chapterWord(group.chapters.length) }} · {{ group.accepted }} accepted</span>
            </th>
            <td :colspan="3" class="py-1 text-end">
              <Button size="sm" variant="outline" class="min-h-11" data-part-gate @click="chapters.gated(`Citations: ${group.title}`, group.chapters)">Check part</Button>
              <Button size="sm" class="ms-1 min-h-11" data-part-accept :disabled="!readyIn(group.chapters).length" @click="chapters.acceptMany(readyIn(group.chapters))">Accept ready ({{ readyIn(group.chapters).length }})</Button>
            </td>
          </tr>
          <tr v-for="line in group.shown" :key="line.id" class="border-b" :class="{ 'bg-accent': line.id === selected }" :data-chapter="line.id" :aria-current="line.id === selected ? 'true' : undefined">
            <td><label class="flex size-11 cursor-pointer items-center justify-center"><input type="checkbox" class="size-5" :aria-label="`Select chapter ${label(line)}`" :checked="picked.includes(line.id)" @change="toggle(line.id)" /></label></td>
            <td class="px-1 font-semibold">{{ line.number }}</td>
            <td class="px-1">
              <RouterLink v-if="linkOf(line)" :to="linkOf(line)!" class="underline underline-offset-2" :data-name="line.id">{{ line.title }}</RouterLink>
              <span v-else :data-name="line.id">{{ line.title }}</span>
              <p v-if="!wide" class="text-muted-foreground text-xs">Citations {{ gateWord(line, entry(line)) }} · Agenda {{ agendaWord(line, entry(line)) }}</p>
            </td>
            <td class="px-1"><span class="rounded-full border px-2 py-0.5 text-xs">{{ STATE_WORDS[line.state] }}</span></td>
            <td v-if="wide" class="px-1">{{ gateWord(line, entry(line)) }}</td>
            <td v-if="wide" class="px-1">{{ agendaWord(line, entry(line)) }}</td>
            <td class="px-1 py-1"><Button size="sm" :variant="line.state === 'accepted' || line.state === 'unwritten' ? 'outline' : 'default'" class="min-h-11" data-primary @click="primary(line)">{{ PRIMARY[line.state] }}</Button></td>
            <td><ChapterMenu :name="label(line)" :written="line.state !== 'unwritten'" @pick="menu(line, $event)" /></td>
          </tr>
        </tbody>
      </table>
    </div>
    <BookResult v-if="chapters.result.value" :result="chapters.result.value" />
    <ChapterOverlay
      v-if="overlay"
      :line="overlay"
      :entry="entry(overlay)"
      @close="overlay = null"
      @draft="fromOverlay((line) => chapters.open(line))"
      @agenda="fromOverlay((line) => chapters.agendas(`Agenda: ${label(line)}`, [line]))"
      @accept="fromOverlay(primary)"
    />
  </div>
</template>
