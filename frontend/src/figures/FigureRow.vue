<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import { dataUrlOf } from "@/api/dossierFile";
import type { DraftFigure } from "@/api/generated/figure/list";
import { getOutput, postWrite } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import ShowInDraft from "@/checks/ShowInDraft.vue";
import { Button } from "@/components/ui/button";
import { writeView } from "@/runs/specs";
import { logged } from "@/stores/console";

// What a sync brings up to date; it leaves every other state as it is.
const SYNCS: readonly string[] = ["missing", "stale"];

// `findings`: what the filed check says of this figure. `onChanged` is a prop, not an emit: Vue drops an emit once
// the person has left the step, and a sync may end after that.
const props = defineProps<{ figure: DraftFigure; findings: readonly string[]; onChanged?: () => Promise<void> }>();
const picture = ref<string | null>(null);
const busy = ref<"look" | "sync" | null>(null);
const problem = ref("");
let asked = 0;

async function show(): Promise<void> {
  const mine = ++asked;
  picture.value = null;
  if (!props.figure.look) return;
  problem.value = "";
  try {
    const url = await dataUrlOf(await getOutput(props.figure.look));
    if (mine === asked) picture.value = url;
  } catch (error) {
    if (mine === asked) problem.value = writeProblem(error, "file");
  }
}

// Each picture of the figure is at one path, so its digest says which it is.
watch([() => props.figure.look, () => props.figure.look_digest], show, { immediate: true });

async function run(what: "look" | "sync", work: () => Promise<void>): Promise<void> {
  if (busy.value !== null) return;
  busy.value = what;
  problem.value = "";
  try {
    await work();
  } catch (error) {
    problem.value = writeProblem(error, what === "look" ? "file" : "list");
  } finally {
    busy.value = null;
  }
}

function look(): Promise<void> {
  return run("look", async () => {
    const payload = await logged("figure look", postWrite(writeView("/api/figure/look"), { figure: props.figure.path }), { open: false });
    const made = payload.look as { action: string; detail: string };
    if (made.action === "failed") return void (problem.value = made.detail);
    await props.onChanged?.();
    await nextTick();
    // The same picture as one that could not be shown before changes nothing in the list.
    if (picture.value === null) await show();
  });
}

function sync(): Promise<void> {
  return run("sync", async () => {
    const result = await confirmThen("/api/figure/sync/write", { paths: [props.figure.path] }, { action: "Update the style", open: false });
    if (result) await props.onChanged?.();
  });
}
</script>

<template>
  <li :data-figure="figure.name" class="flex flex-wrap items-start gap-x-4 gap-y-2 px-4 py-3">
    <img v-if="picture" :src="picture" :alt="figure.name" class="max-h-64 max-w-full rounded-md border bg-white object-contain sm:max-w-80">
    <div class="flex min-w-0 flex-1 basis-64 flex-col gap-1">
      <h2 class="font-semibold wrap-anywhere">{{ figure.name }}</h2>
      <p v-if="figure.line === null">Not in the draft. To place it, put this in the text: <code class="bg-muted rounded px-1 text-xs whitespace-pre-wrap">{{ figure.marker }}</code></p>
      <p class="text-muted-foreground">{{ figure.said }}</p>
      <ul v-if="findings.length" :aria-label="`Findings on ${figure.name}`" class="flex list-disc flex-col gap-1 ps-5">
        <li v-for="(finding, index) in findings" :key="index" data-figure-finding class="wrap-anywhere">{{ finding }}</li>
      </ul>
      <p v-if="problem" role="alert" class="text-destructive break-words whitespace-pre-line">{{ problem }}</p>
      <div class="flex flex-wrap gap-2 pt-1">
        <ShowInDraft v-if="figure.line !== null" :line="figure.line" />
        <Button v-if="!picture" size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === 'look' || undefined" @click="look">{{ busy === "look" ? "Drawing it…" : "Look" }}</Button>
        <Button v-if="SYNCS.includes(figure.sync)" size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === 'sync' || undefined" @click="sync">Update the style…</Button>
      </div>
    </div>
  </li>
</template>
