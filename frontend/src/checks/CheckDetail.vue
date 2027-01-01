<script setup lang="ts">
import { computed, ref } from "vue";

import type { Payload } from "@/api/commands";
import type { CheckAuthor, CheckFinding, CheckResult } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import ReadingLine from "@/cards/reader/ReadingLine.vue";
import { useReadings } from "@/cards/reader/readings";
import { Button } from "@/components/ui/button";
import { names } from "@/document/focus";
import { ageOf } from "@/landing/age";
import { timeOf } from "@/lib/day";
import RunsView from "@/runs/RunsView.vue";
import { CHECK_RUNS, type Run } from "@/workspace/catalogue";

import AuthorshipDetail from "./AuthorshipDetail.vue";
import DownloadMenu from "./DownloadMenu.vue";
import FindingsTable from "./FindingsTable.vue";
import OnlyPaper from "./OnlyPaper.vue";
import { type Check, waitFor } from "./questions";
import ReaderRun from "./ReaderRun.vue";
import { useReading } from "./reading";
import ReadReport from "./ReadReport.vue";
import type { CheckRuns } from "./runs";

type File = (aid: string, run: Run, body: Record<string, unknown>) => Promise<Payload | null>;

const props = defineProps<{ draft: string; check: Check; result: CheckResult; findings: readonly CheckFinding[] | null; authors: readonly CheckAuthor[] | null; reading: boolean; runs: CheckRuns; paper?: string; alone: boolean; old?: string; file: File; refile?: (aid: string, run: Run, body: Record<string, unknown>) => Promise<void> }>();
const emit = defineEmits<{ run: []; make: []; back: []; stop: [] }>();
const more = ref(false);
const whole = ref(false);
const undownloaded = ref("");
// The form under which the last run was refused says why itself.
const inForm = ref(false);
// The form's own run leaves it enabled, or its button would lose the keyboard focus; it takes no second press by itself.
const formRuns = ref(false);

const mine = computed(() => props.runs.running === props.check.aid);
const making = computed(() => mine.value && props.runs.making);
const running = computed(() => mine.value && !props.runs.making);
const filed = computed(() => Object.keys(props.result.files).length > 0);
const problem = computed(() => (inForm.value && (more.value || props.result.needs) ? "" : props.runs.problems[props.check.aid]) || props.runs.skipped[props.check.aid] || undownloaded.value);
const waits = computed(() => props.runs.running !== null && !formRuns.value);
const authorship = computed(() => props.check.aid === "authorship");
// Its Run asks an agent, and so waits for no check.
const agents = computed(() => props.check.run === null);
const { states, old: changed } = useReading(props.draft, () => (agents.value ? props.result : null));
const readings = agents.value ? useReadings(() => props.draft) : ref([]);
const age = computed(() => (agents.value ? props.result.read : props.result.modified));
const blocked = computed(() => (props.runs.running === null ? null : waitFor(props.runs.running, props.runs.several)));
// Its own run shows on its button, and is said here for the forms it disables; the run that makes its PDF is not that one.
const saysWait = computed(() => waits.value && ((!mine.value && !agents.value) || making.value || more.value || authorship.value || Boolean(props.result.needs)));
// The paper a link asks about. Authorship names none.
const only = computed(() => (authorship.value ? undefined : props.paper));
const named = computed(() => {
  const key = only.value;
  return key === undefined ? props.findings : props.findings && props.findings.filter((each) => names([each.citekey, each.text, each.note].join("\n"), key));
});
const fixed = computed(() => ({ draft: props.draft }));
const baseline = computed((): Record<string, string> => (props.result.files.json ? { baseline: props.result.files.json } : {}));
const print = computed(() => CHECK_RUNS[props.check.aid]![0]!);
const labels = computed(() => ({ ...(props.check.run ? { [props.check.run]: "Run with options…" } : {}), [print.value]: "Print to the console" }));
// Beside the query form, not the two that ask for the same query.
const others = computed(() => CHECK_RUNS[props.check.aid]!.filter((run) => !props.result.needs || ![props.check.run, print.value].includes(run)));

function begin(): void {
  undownloaded.value = "";
  inForm.value = false;
}

function press(): void {
  if (mine.value) return;
  begin();
  emit("run");
}

function make(): void {
  begin();
  emit("make");
}

async function fromForm(run: Run, body: Record<string, unknown>): Promise<Payload | null> {
  begin();
  formRuns.value = true;
  try {
    return await props.file(props.check.aid, run, body);
  } catch (error) {
    inForm.value = true;
    throw error;
  } finally {
    formRuns.value = false;
  }
}

// With no renders, which are most of the wait.
async function again(): Promise<void> {
  begin();
  formRuns.value = true;
  await props.refile!(props.check.aid, props.check.run!, { draft: props.draft, formats: ["md"] });
  formRuns.value = false;
}

// The page shows this report itself, so the form shows no file.
async function query(run: Run, body: Record<string, unknown>): Promise<null> {
  await fromForm(run, body);
  return null;
}
</script>

<template>
  <section :data-check-detail="check.aid" :aria-label="check.label" :aria-busy="mine || (findings === null && reading) || undefined" class="flex min-w-0 flex-col items-start gap-3">
    <Button v-if="alone" data-checks-back size="sm" variant="ghost" class="-ms-3" @click="emit('back')"><span aria-hidden="true">‹</span> All checks</Button>
    <div>
      <h2 tabindex="-1" class="text-base font-semibold outline-none">{{ check.label }}<span v-if="result.slow" class="text-xs font-normal text-amber-800 dark:text-amber-300">{{ " slow" }}</span></h2>
      <p class="text-muted-foreground">{{ check.asks }}</p>
    </div>
    <div v-if="result.said !== null || !readings.length">
      <p data-check-said class="font-semibold">{{ result.said ?? "Not run yet." }}</p>
      <template v-if="result.stale">
        <p v-for="words in agents ? changed : [old ?? 'older than the draft']" :key="words" data-check-old class="text-xs text-amber-700 dark:text-amber-300">{{ words }}</p>
      </template>
    </div>
    <OnlyPaper v-if="only" :only="only" />
    <p v-if="only && filed && named && !named.length" data-none-named role="status" class="text-muted-foreground">No finding here names {{ only }}</p>
    <AuthorshipDetail v-if="authorship" :draft="draft" :authors="authors" :modified="result.modified" :behind="runs.behind[check.aid] === true && !mine" :waits="waits" :refile="again" />
    <FindingsTable v-else-if="named?.length" :key="only" :findings="named" :finds="check.finds" class="w-full" />
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <ReadingLine v-if="agents" :draft="draft" />
    <div v-if="!result.needs || filed" class="flex flex-wrap items-center gap-2">
      <ReaderRun v-if="agents" :draft="draft" :states="states" />
      <Button v-else-if="!result.needs" data-check-run size="sm" variant="outline" class="aria-disabled:opacity-50" :disabled="runs.running !== null && !running" :aria-describedby="saysWait && !running ? 'check-waits' : undefined" :aria-disabled="running || undefined" @click="press">{{ running ? "Running…" : result.said === null ? "Run" : "Run again" }}</Button>
      <Button v-if="mine" data-check-stop size="sm" variant="outline" @click="emit('stop')">Stop</Button>
      <span v-if="saysWait && !result.needs" id="check-waits" data-check-waits class="text-muted-foreground text-xs">{{ blocked }}</span>
      <Button v-if="result.files.md" data-read-report size="sm" variant="outline" :aria-expanded="whole" @click="whole = !whole">{{ whole ? "Close the report" : "Read the report" }}</Button>
      <DownloadMenu v-if="filed" :name="check.label" :files="result.files" :makes="!agents && !result.files.pdf && !result.needs" :making="making" :blocked="blocked" @make="make" @failed="undownloaded = writeProblem($event, 'file')" />
      <span v-if="result.modified" data-check-age :title="age ? timeOf(age) : undefined" class="text-muted-foreground text-xs">{{ age ? ageOf(age) : "age unknown" }}</span>
      <span v-if="result.chosen" data-check-chosen class="text-muted-foreground text-xs">{{ result.chosen }}</span>
    </div>
    <ReadReport v-if="whole && result.files.md" :draft="draft" :name="check.label" :path="result.files.md" :modified="result.modified" :only="only" />
    <template v-if="result.needs">
      <p data-check-needs>{{ result.needs }}</p>
      <p v-if="saysWait" id="check-waits" data-check-waits class="text-muted-foreground text-xs">{{ blocked }}</p>
      <fieldset data-check-query :disabled="waits" :aria-describedby="saysWait ? 'check-waits' : undefined" class="w-full">
        <RunsView :runs="[check.run!]" :fixed="fixed" :title="check.label" :file="query" />
      </fieldset>
    </template>
    <details v-if="!result.needs || filed" data-check-more class="w-full" @toggle="more = ($event.target as HTMLDetailsElement).open">
      <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
      <fieldset v-if="more" :disabled="waits" :aria-describedby="saysWait ? 'check-waits' : undefined" class="mt-2">
        <RunsView ask-first :runs="others" :fixed="fixed" :preset="baseline" :labels="labels" :title="check.label" :file="fromForm" />
      </fieldset>
    </details>
  </section>
</template>
