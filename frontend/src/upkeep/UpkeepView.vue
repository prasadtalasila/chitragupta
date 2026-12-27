<script setup lang="ts">
import { computed, nextTick, onMounted, onScopeDispose, reactive, ref } from "vue";

import type { UpkeepJob } from "@/api/generated/draft/dossier/upkeep";
import { writeProblem } from "@/api/problems";
import { getUpkeep } from "@/api/upkeep";
import { confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { Button } from "@/components/ui/button";
import { bufferKey, buffers } from "@/editor/buffers";
import RunsView from "@/runs/RunsView.vue";
import { useShellStore } from "@/stores/shell";
import { wordsOf } from "@/versions/outcome";
import { WAIT } from "@/versions/runs";

import { FORM_LABELS, FORMS, type Job, JOBS } from "./jobs";

type Write = NonNullable<Job["write"]>;

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a write may end after that.
const props = defineProps<{ draft: string; onChanged?: () => void }>();
const shell = useShellStore();
const root = ref<HTMLElement | null>(null);
const states = reactive<Record<string, UpkeepJob>>({});
const read = ref(false);
const unread = ref("");
const busy = ref<string | null>(null);
// What each job's last run listed, did or was refused for, by the job.
const listed = reactive<Record<string, readonly string[]>>({});
const done = reactive<Record<string, readonly string[]>>({});
const problems = reactive<Record<string, string>>({});
const more = ref(false);
// Text an editor kept as it was taken down, which happens as this page is put in its place.
const kept = ref<readonly string[]>([]);
let asked = 0;

function unsaved(write: Write): boolean {
  return write.edits.some((name) => kept.value.includes(name));
}

const rows = computed(() =>
  JOBS.map((job) => {
    const state = states[job.id];
    const write = job.write && !(job.write.after && !(state?.found && listed[job.id])) ? job.write : null;
    // Why its write is off, first what lasts.
    const why = !write || !state ? null : !state.found ? "said" : state.blocked ? "blocked" : unsaved(write) ? "unsaved" : busy.value !== null && busy.value !== job.id ? "wait" : null;
    return { ...job, state, write, why, checks: !job.write || job.write.after };
  }),
);

async function load(): Promise<void> {
  const mine = ++asked;
  try {
    const { jobs } = await getUpkeep(props.draft);
    if (mine !== asked) return;
    for (const job of jobs) {
      states[job.job] = job;
      // Listed before what changed, so it may no longer hold.
      delete listed[job.job];
    }
    [read.value, unread.value] = [true, ""];
  } catch (error) {
    if (mine === asked) unread.value = writeProblem(error);
  }
}

async function look(id: string): Promise<void> {
  if (busy.value !== null) return;
  busy.value = id;
  problems[id] = "";
  done[id] = [];
  try {
    const [found] = (await getUpkeep(props.draft, id)).jobs;
    states[id] = found!;
    listed[id] = found!.lines;
    shell.said = found!.said;
  } catch (error) {
    problems[id] = writeProblem(error);
  } finally {
    busy.value = null;
  }
}

// Its button is off or gone once there is nothing left to do. Focus the person has moved stays where it is.
async function focusOn(id: string): Promise<void> {
  await nextTick();
  const at = document.activeElement!;
  if (at === document.body || at.matches(":disabled, [data-confirm-write] *")) root.value?.querySelector<HTMLElement>(`[data-job="${id}"]`)?.focus();
}

async function write(id: string, { route, action }: Write): Promise<void> {
  if (busy.value !== null) return;
  problems[id] = "";
  busy.value = id;
  try {
    const result = await confirmThen(route, { draft: props.draft }, { action, open: false });
    if (!result) return;
    done[id] = [String(result.payload.said), ...wordsOf(result)];
    shell.said = `Done: ${action}`;
    props.onChanged?.();
    await load();
    await focusOn(id);
  } catch (error) {
    problems[id] = writeProblem(error);
  } finally {
    busy.value = null;
  }
}

function wrote(): void {
  props.onChanged?.();
  void load();
}

onMounted(() => {
  kept.value = ["", "sections.md"].filter((name) => buffers.has(bufferKey(props.draft, name)));
  void load();
});
onScopeDispose(() => (asked = Infinity));
defineExpose({ reload: load });
</script>

<template>
  <section ref="root" aria-label="Upkeep" data-upkeep class="flex flex-col gap-4 text-sm">
    <div v-if="unread" class="flex flex-wrap items-center gap-2">
      <p data-upkeep-problem role="alert" class="text-destructive break-words whitespace-pre-line">{{ unread }}</p>
      <Button size="sm" variant="outline" @click="load">Try again</Button>
    </div>
    <p v-else-if="!read" role="status">Reading what there is to do…</p>
    <ul v-if="read" class="divide-y rounded-md border">
      <li v-for="{ id, label, does, state, write: writes, why, checks } in rows" :key="id" :data-job="id" tabindex="-1" class="flex outline-none flex-wrap items-start gap-x-4 gap-y-2 px-4 py-3">
        <div class="flex min-w-0 flex-1 basis-72 flex-col gap-1">
          <h2 class="font-semibold">{{ label }}</h2>
          <p data-job-does class="text-muted-foreground">{{ does }}</p>
          <p v-if="state" :id="`${id}-said`" data-job-said :class="state.found && 'font-semibold'">{{ state.said }}</p>
          <ul v-if="listed[id]?.length" :aria-label="`${label}: what was found`" class="flex list-disc flex-col gap-1 ps-5">
            <li v-for="line in listed[id]" :key="line" data-job-line class="wrap-anywhere">{{ line }}</li>
          </ul>
          <div v-if="done[id]?.length" data-job-done class="text-green-800 dark:text-green-300">
            <p v-for="line in done[id]" :key="line">{{ line }}</p>
          </div>
          <p v-if="problems[id]" role="alert" class="text-destructive break-words whitespace-pre-line">{{ problems[id] }}</p>
        </div>
        <div class="flex max-w-full flex-col items-start gap-1 sm:max-w-64 sm:items-end">
          <div class="flex flex-wrap gap-2">
            <Button v-if="checks || (state?.found && !listed[id])" size="sm" variant="outline" class="aria-disabled:opacity-50" :disabled="busy !== null && busy !== id" :aria-disabled="busy === id || undefined" :aria-describedby="busy !== null && busy !== id ? `${id}-wait` : undefined" @click="look(id)">{{ checks ? (busy === id ? "Checking…" : "Check") : "Show" }}</Button>
            <Button v-if="writes" size="sm" variant="outline" :disabled="why !== null" :aria-disabled="busy === id || undefined" class="aria-disabled:opacity-50" :aria-describedby="why ? `${id}-${why}` : undefined" @click="write(id, writes)">{{ writes.label }}</Button>
          </div>
          <p v-if="why === 'blocked'" :id="`${id}-blocked`" class="text-muted-foreground text-xs">{{ state!.blocked }}</p>
          <p v-if="why === 'unsaved'" :id="`${id}-unsaved`" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</p>
          <p v-if="busy !== null && busy !== id" :id="`${id}-wait`" class="text-muted-foreground text-xs">{{ WAIT }}</p>
        </div>
      </li>
    </ul>
    <details v-if="read" data-upkeep-more @toggle="more = ($event.target as HTMLDetailsElement).open">
      <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
      <RunsView v-if="more" class="mt-2" ask-first :runs="FORMS" :labels="FORM_LABELS" :fixed="{ draft }" title="Upkeep" @wrote="wrote" />
    </details>
  </section>
</template>
