<script setup lang="ts">
import { computed, nextTick, onMounted, onScopeDispose, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { Payload } from "@/api/commands";
import { useOutsideChanges } from "@/cards/outside";
import { onReading } from "@/cards/reader/filed";
import { Button } from "@/components/ui/button";
import { useShellWidth } from "@/composables/useShellWidth";
import { useShellStore } from "@/stores/shell";
import type { Run } from "@/workspace/catalogue";

import CheckDetail from "./CheckDetail.vue";
import CheckList from "./CheckList.vue";
import OtherReport from "./OtherReport.vue";
import { checkOf } from "./questions";
import { useCheckRuns } from "./runs";
import { useChecks } from "./useChecks";

// The page's own width from which the list and a check with its table fit side by side.
const BESIDE = 560;

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a run may end after that.
const props = defineProps<{ draft: string; onChanged?: () => void }>();
const route = useRoute();
const router = useRouter();
const shell = useShellStore();
const store = useCheckRuns();
const runs = store.of(props.draft);
const root = ref<HTMLElement | null>(null);
const width = ref(Infinity);
const alone = computed(() => width.value < BESIDE);
const { checks, others, other, only, aid, open, findings, authors, reading, unread, read, take } = useChecks(props.draft, () => alone.value);
const current = computed(() => aid.value ?? other.value?.kind ?? null);
// The list is the history entry before this one.
let pushed = false;

useShellWidth(root, (found) => (width.value = found));
onMounted(read);
onReading(() => void read());
onScopeDispose(useOutsideChanges({ draft: props.draft, enabled: true }, ["reader"], () => void read()));
watch(
  () => runs.ended,
  (ended) => {
    const { aid: ran, several, making, halted, checks: found } = ended!;
    if (!found) return void read();
    take(ran, found);
    if (several || runs.problems[ran] || runs.skipped[ran]) return;
    if (halted) return void (shell.said = "Stopped");
    shell.said = making ? "Done: Make the PDF" : `${checkOf(ran)!.label}: ${found.find((each) => each.aid === ran)!.said}`;
  },
);
defineExpose({ reload: read });

async function choose(chosen: string): Promise<void> {
  // A paper a link narrowed this check to, and a version it named, are not the next one's.
  const to = { query: { ...route.query, check: chosen, key: undefined, at: undefined } };
  if (!alone.value) return void router.replace(to);
  await router.push(to);
  pushed = true;
  await nextTick();
  root.value?.querySelector<HTMLElement>("[data-check-detail] h2")?.focus();
}

function back(): void {
  if (pushed) router.back();
  else void router.replace({ query: { ...route.query, check: undefined } });
}

// Back on the list, by this page's button or the browser's: the check just left holds the place.
watch(current, async (now, before) => {
  if (now !== null || before === null) return;
  pushed = false;
  await nextTick();
  if (document.activeElement !== document.body) return;
  root.value?.querySelector<HTMLElement>(`[data-check="${before}"]`)?.focus();
});

async function runOne(making = false): Promise<void> {
  shell.said = "";
  await store.run(props.draft, [aid.value!], { making });
  props.onChanged?.();
}

async function runAll(): Promise<void> {
  const chosen = checks.value!.filter((each) => !each.slow && each.needs === null && checkOf(each.aid)!.run).map((each) => each.aid);
  await store.run(props.draft, chosen, { several: true });
  shell.said = runs.stopped ? "Stopped" : "Done: Run all but slow";
  props.onChanged?.();
}

async function file(filed: string, run: Run, body: Record<string, unknown>): Promise<Payload | null> {
  shell.said = "";
  try {
    return await store.file(props.draft, filed, run, body);
  } finally {
    props.onChanged?.();
  }
}

async function refile(filed: string, run: Run, body: Record<string, unknown>): Promise<void> {
  await store.refile(props.draft, filed, run, body);
  props.onChanged?.();
}
</script>

<template>
  <div ref="root" data-checks class="text-sm">
    <p v-if="!checks && !unread" role="status">Reading the checks…</p>
    <div v-if="unread" class="mb-3 flex flex-wrap items-center gap-2">
      <p role="alert" class="text-destructive">{{ unread }}</p>
      <Button data-checks-again size="sm" variant="outline" @click="read">Try again</Button>
    </div>
    <div v-if="checks" class="grid items-start gap-6" :class="!alone && 'grid-cols-[11rem_minmax(0,1fr)]'">
      <CheckList v-if="!alone || !current" :checks="checks" :others="others" :current="current" :runs="runs" :class="!alone && 'sticky top-0'" @choose="choose" @all="runAll" @stop="store.stop(draft)" />
      <CheckDetail v-if="open" :key="open.aid" :draft="draft" :check="checkOf(open.aid)!" :result="open" :findings="findings" :authors="authors" :reading="reading" :runs="runs" :paper="only" :alone="alone" :file="file" :refile="refile" @stop="store.stop(draft)" @run="runOne()" @make="runOne(true)" @back="back" />
      <OtherReport v-else-if="other" :key="other.kind" :draft="draft" :report="other" :only="only" :alone="alone" @back="back" />
    </div>
  </div>
</template>
