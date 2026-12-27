<script setup lang="ts">
import { computed, onMounted, onScopeDispose, ref, watch } from "vue";

import type { Payload } from "@/api/commands";
import { getFigures } from "@/api/figures";
import type { FigureListPayload } from "@/api/generated/figure/list";
import type { CheckResult } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import { getResults } from "@/api/results";
import CheckDetail from "@/checks/CheckDetail.vue";
import { FIGURE } from "@/checks/questions";
import { useCheckRuns } from "@/checks/runs";
import ShowInDraft from "@/checks/ShowInDraft.vue";
import { Button } from "@/components/ui/button";
import RunsView from "@/runs/RunsView.vue";
import { useShellStore } from "@/stores/shell";
import type { Run } from "@/workspace/catalogue";

import FigureConventions from "./FigureConventions.vue";
import FigureRow from "./FigureRow.vue";
import NewFigure from "./NewFigure.vue";

const FORMS: readonly Run[] = ["GET /api/figure/check", "GET /api/figure/sync/check", "POST /api/figure/sync/write", "POST /api/figure/look", "POST /api/figure/look/draft"];
const LABELS = {
  "GET /api/figure/check": "Check one figure against every rule…",
  "GET /api/figure/sync/check": "Which need the house style…",
  "POST /api/figure/sync/write": "Update the style of several…",
  "POST /api/figure/look": "Draw one figure…",
  "POST /api/figure/look/draft": "Show the page a figure is on…",
} as const;

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a run may end after that.
const props = defineProps<{ draft: string; onChanged?: () => void }>();
const shell = useShellStore();
const store = useCheckRuns();
const runs = store.of(props.draft);
const list = ref<FigureListPayload | null>(null);
const result = ref<CheckResult | null>(null);
const problem = ref("");
const more = ref(false);
let asked = 0;

const paths = computed(() => list.value!.figures.map((each) => each.path));
// A finding on a figure that has gone since stays with the check, and each other one with its figure.
const others = computed(() => result.value!.findings.filter((each) => !paths.value.includes(each.text)));

function on(path: string): string[] {
  return (result.value?.findings ?? []).flatMap((each) => (each.text === path && each.note ? [each.note] : []));
}

function take(checks: readonly CheckResult[]): void {
  result.value = checks.find((each) => each.aid === FIGURE.aid) ?? null;
}

async function read(): Promise<void> {
  const mine = ++asked;
  problem.value = "";
  try {
    const found = await getFigures(props.draft);
    if (mine !== asked) return;
    list.value = found;
    // The core refuses a check by name that the draft has none of.
    const has = (await getResults(props.draft, null)).checks.some((each) => each.aid === FIGURE.aid);
    const checks = has ? (await getResults(props.draft, FIGURE.aid)).checks : [];
    if (mine === asked) take(checks);
  } catch (error) {
    if (mine === asked) problem.value = writeProblem(error);
  }
}

watch(
  () => runs.ended,
  (ended) => {
    const { aid, making, checks } = ended!;
    if (aid !== FIGURE.aid) return;
    if (!checks) return void read();
    take(checks);
    if (runs.problems[aid] || runs.skipped[aid]) return;
    shell.said = making ? "Done: Make the PDF" : `${FIGURE.label}: ${result.value!.said}`;
  },
);

async function run(making = false): Promise<void> {
  shell.said = "";
  await store.run(props.draft, [FIGURE.aid], { making });
  props.onChanged?.();
}

async function file(aid: string, asked: Run, body: Record<string, unknown>): Promise<Payload | null> {
  shell.said = "";
  try {
    return await store.file(props.draft, aid, asked, body);
  } finally {
    props.onChanged?.();
  }
}

onMounted(read);
onScopeDispose(() => (asked = Infinity));
defineExpose({ reload: read });
</script>

<template>
  <section aria-label="Figures" data-figures class="flex flex-col gap-6 text-sm">
    <div v-if="problem" class="flex flex-wrap items-center gap-2">
      <p data-figures-problem role="alert" class="text-destructive break-words whitespace-pre-line">{{ problem }}</p>
      <Button size="sm" variant="outline" @click="read">Try again</Button>
    </div>
    <p v-else-if="!list" role="status">Reading the figures…</p>
    <template v-if="list">
      <div class="flex flex-col gap-3">
        <NewFigure :folder="list.folder" :layouts="list.layouts" :on-made="read" />
        <p v-if="!list.figures.length && !list.missing.length" data-no-figures>This draft has no figures yet.</p>
        <ul v-if="list.figures.length" aria-label="The draft's figures" class="divide-y rounded-md border">
          <FigureRow v-for="each in list.figures" :key="each.name" :figure="each" :findings="on(each.path)" :on-changed="read" />
        </ul>
        <div v-for="each in list.missing" :key="each.name" data-missing-figure class="flex flex-wrap items-center gap-2">
          <p><strong class="font-semibold">{{ each.name }}</strong> The draft names this figure, and it has no file.</p>
          <ShowInDraft :line="each.line" />
        </div>
      </div>
      <CheckDetail v-if="result" :draft="draft" :check="FIGURE" :result="result" :findings="others" :authors="null" :reading="false" :runs="runs" :alone="false" old="older than the draft or a figure" :file="file" @run="run()" @make="run(true)" />
      <FigureConventions :draft="draft" :conventions="list.conventions" @added="read" />
      <details data-figures-more @toggle="more = ($event.target as HTMLDetailsElement).open">
        <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
        <RunsView v-if="more" class="mt-2" ask-first :runs="FORMS" :labels="LABELS" :fixed="{ draft }" :preset="paths.length ? { figure: paths[0]! } : {}" title="Figures" @wrote="read" />
      </details>
    </template>
  </section>
</template>
