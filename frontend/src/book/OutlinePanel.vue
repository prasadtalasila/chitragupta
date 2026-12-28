<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate, type RouteLocationNormalized } from "vue-router";

import { alignSpec, showSpec } from "@/api/book";
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import type { SpecShowPayload } from "@/api/generated/draft/spec/show";
import { writeProblem } from "@/api/problems";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import RunsView from "@/runs/RunsView.vue";
import { useBookStore } from "@/stores/book";
import { logged } from "@/stores/console";

import BookNext from "./BookNext.vue";
import { alignLines } from "./alignLines";
import { STOP_MARKS } from "./marks";
import { BOOK_ROWS } from "./rows";
import { stageNext, stageOfStop } from "./stages";
import { specProblems } from "./specProblems";

type View = "read" | "edit" | "diff";

const SAVE_FIRST = "Save or discard your edit before signing.";

const props = defineProps<{ pipeline: SpecPipelinePayload; book: string }>();
const books = useBookStore();
const shown = ref<SpecShowPayload | null>(null);
const view = ref<View>("read");
const draft = ref("");
// The text and digest the edit was started from: a refresh moves `shown`, never this, so a save is checked against what the person saw.
const origin = ref<{ text: string; digest: string } | null>(null);
const problems = ref<string[]>([]);
const result = ref<{ title: string; lines: readonly string[] } | null>(null);
const busy = ref(false);
const failure = ref<string | null>(null);

const spec = computed(() => props.pipeline.spec);
const next = computed(() => stageNext(props.pipeline, "outline")!);
const signoff = computed(() => props.pipeline.stops.find((found) => found.id === "signoff_1")!);
const dirty = computed(() => origin.value !== null && draft.value !== origin.value.text);
const changed = computed(() => dirty.value && shown.value!.digest !== origin.value!.digest);
const counts = computed(() => Object.entries(spec.value?.breakdown ?? {}).map(([kind, count]) => `${count} ${kind}${count === 1 ? "" : "s"}`).join(" · "));
const moved = computed(() => new Set(spec.value?.chapters?.moved ?? []));
const specStop = computed(() => props.pipeline.stops.find((found) => found.id === "spec")!);
const parseProblems = computed(() => (specStop.value.state === "problems" ? specProblems(specStop.value.detail!) : []));

async function load(): Promise<void> {
  try {
    const found = await logged("draft spec show", showSpec(props.book));
    if (!dirty.value) {
      draft.value = found.text!;
      origin.value = { text: found.text!, digest: found.digest! };
    }
    shown.value = found;
    failure.value = null;
  } catch (error) {
    failure.value = writeProblem(error);
  }
}

watch(() => [props.book, spec.value?.digest, spec.value?.recorded], load, { immediate: true });

async function save(): Promise<void> {
  busy.value = true;
  problems.value = [];
  try {
    const body = { book: props.book, text: draft.value, base: origin.value!.digest };
    const saved = await confirmThen("/api/draft/spec/write", body, { action: "Save the outline" });
    if (saved === null) return;
    origin.value = { ...origin.value!, text: draft.value };
    result.value = { title: "Saved", lines: [saved.payload.state === "signed" ? "The text is the one that was signed." : "Saved. The outline is not signed: sign it to approve this text."] };
    await Promise.all([load(), books.refresh(props.book)]);
  } catch (error) {
    problems.value = specProblems(writeProblem(error));
  } finally {
    busy.value = false;
  }
}

async function align(): Promise<void> {
  try {
    result.value = { title: "Align check", lines: alignLines(await logged("draft spec align", alignSpec(props.book))) };
  } catch (error) {
    result.value = { title: "Align check", lines: [writeProblem(error)] };
  }
}

// The name is remembered per browser, a convenience only: the dialog shows the words recorded with it.
const SIGNER = { name: "by", label: "Signed as", required: false, remember: "chitragupta.signoff.by" };

async function sign(): Promise<void> {
  const signed = await confirmThen("/api/draft/spec/sign", { book: props.book }, { action: "Sign the outline", field: SIGNER });
  if (signed === null) return;
  result.value = { title: "Sign the outline", lines: authoredShown(signed, `Signed at digest ${String(signed.payload.digest)}.`).lines };
  await books.refresh(props.book);
}

function discard(): void {
  draft.value = shown.value!.text!;
  origin.value = { text: draft.value, digest: shown.value!.digest! };
  problems.value = [];
}

const LOSS = "Your unsaved edit to spec.md will be lost. Leave anyway?";

function staying(to: RouteLocationNormalized, from: RouteLocationNormalized): boolean {
  return to.params.book === from.params.book && stageOfStop(String(to.query.stop ?? "outline")) === "outline";
}

function leave(to: RouteLocationNormalized, from: RouteLocationNormalized): boolean {
  return !dirty.value || staying(to, from) || window.confirm(LOSS);
}

function unload(event: BeforeUnloadEvent): void {
  if (dirty.value) event.preventDefault();
}

onBeforeRouteUpdate(leave);
onBeforeRouteLeave(leave);
onMounted(() => window.addEventListener("beforeunload", unload));
onBeforeUnmount(() => window.removeEventListener("beforeunload", unload));

function mark(line: string): string {
  return line.startsWith("+") && !line.startsWith("+++") ? "text-green-700 dark:text-green-400" : line.startsWith("-") && !line.startsWith("---") ? "text-destructive" : "";
}

const diffNote = computed(() => {
  if (spec.value?.state === "unsigned") return "Nothing has been signed yet, so there is nothing to compare.";
  if (shown.value?.diff === null) return "No copy of the signed text was kept. Sign the outline again to keep one.";
  return shown.value?.diff?.length ? null : "No change since the sign-off.";
});
</script>

<template>
  <div class="flex flex-col gap-3 text-sm" data-outline>
    <BookNext :next="next" :book="book">
      <template v-if="next.rule !== 'signed'" #default>
        <Button v-if="next.rule === 'fix-outline'" class="min-h-11" data-next-go @click="view = 'edit'">Edit the outline</Button>
        <template v-else>
          <p v-if="dirty" id="sign-waits" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</p>
          <Button class="min-h-11" data-action="sign-outline" :disabled="dirty" :aria-describedby="dirty ? 'sign-waits' : undefined" @click="sign">Sign the outline…</Button>
        </template>
      </template>
    </BookNext>
    <section aria-label="Sign-off" class="flex flex-wrap items-center gap-3 rounded-md border p-3">
      <div class="flex min-w-0 flex-1 flex-col gap-1">
        <p class="font-semibold">{{ pipeline.title ?? book }} <span class="text-muted-foreground text-xs">({{ STOP_MARKS[signoff.state].words }})</span></p>
        <p v-if="signoff.state === 'done'" data-detail>{{ signoff.detail }}</p>
        <ul v-if="parseProblems.length" role="alert" class="text-destructive">
          <li v-for="found in parseProblems" :key="found">{{ found }}</li>
        </ul>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" data-action="align" :disabled="!spec" @click="align">Align check</Button>
        <template v-if="next.rule === 'signed'">
          <Button size="sm" variant="outline" data-action="sign-outline" :disabled="dirty" @click="sign">Sign the outline…</Button>
          <p v-if="dirty" class="text-muted-foreground w-full text-xs">{{ SAVE_FIRST }}</p>
        </template>
      </div>
    </section>
    <p v-if="failure" role="alert" class="text-destructive">{{ failure }}</p>
    <div v-if="shown" class="grid gap-3 md:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
      <nav aria-label="Outline" class="flex flex-col gap-1">
        <p class="text-muted-foreground text-xs uppercase">Outline</p>
        <p v-if="counts" class="text-xs">{{ counts }}</p>
        <ul class="flex flex-col gap-1">
          <li v-for="unit in shown.units" :key="unit.id" :style="{ paddingInlineStart: `${(unit.depth - 1) * 0.75}rem` }" :class="{ 'font-semibold': unit.depth === 1 }">
            {{ unit.title }}
            <span v-if="moved.has(unit.id)" class="rounded-full border px-2 text-xs">changed</span>
          </li>
        </ul>
      </nav>
      <section aria-label="spec.md" class="flex min-w-0 flex-col gap-2" data-paper>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="font-semibold">spec.md</h3>
          <Tabs activation-mode="manual" :model-value="view" @update:model-value="view = $event as View">
            <TabsList aria-label="View of spec.md">
              <TabsTrigger value="read">Read</TabsTrigger>
              <TabsTrigger value="edit">Edit</TabsTrigger>
              <TabsTrigger value="diff">Diff since sign-off</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        <pre v-if="view === 'read'" class="max-h-[60vh] overflow-auto rounded-md border p-3 text-xs whitespace-pre-wrap" tabindex="0">{{ shown.text }}</pre>
        <template v-else-if="view === 'edit'">
          <textarea v-model="draft" aria-label="spec.md text" spellcheck="false" class="border-input bg-background min-h-[40vh] rounded-md border p-3 font-mono text-xs" />
          <div v-if="changed" role="alert" data-outline-changed class="text-destructive flex flex-wrap items-center gap-2 text-xs">
            <p>spec.md changed on disk since you began editing, so saving your text is refused. Keep editing to copy it out, or reload and lose it.</p>
            <Button size="sm" variant="outline" data-action="reload-outline" @click="discard">Reload from disk</Button>
          </div>
          <ul v-if="problems.length" role="alert" class="text-destructive text-xs">
            <li v-for="found in problems" :key="found">{{ found }}</li>
          </ul>
          <div class="flex gap-2">
            <Button size="sm" data-action="save-outline" :disabled="!dirty || busy || changed" @click="save">Save</Button>
            <Button size="sm" variant="outline" data-action="discard-outline" :disabled="!dirty || busy" @click="discard">Discard changes</Button>
          </div>
        </template>
        <template v-else>
          <p v-if="diffNote" role="status">{{ diffNote }}</p>
          <pre v-else class="max-h-[60vh] overflow-auto rounded-md border p-3 text-xs whitespace-pre-wrap" tabindex="0"><span v-for="(line, index) in shown.diff" :key="index" :class="mark(line)" class="block">{{ line }}</span></pre>
          <p v-if="dirty" class="text-muted-foreground text-xs">Save your edit to include it here.</p>
        </template>
        <section v-if="result" aria-label="Results" role="status" data-outline-result class="rounded-md border p-3">
          <h4 class="font-semibold">{{ result.title }}</h4>
          <p v-for="(line, index) in result.lines" :key="index" class="whitespace-pre-wrap">{{ line }}</p>
        </section>
      </section>
    </div>
    <details class="rounded-md border p-3">
      <summary class="cursor-pointer">Seed the chapters from the outline</summary>
      <RunsView :runs="BOOK_ROWS.outline!" :fixed="{ book: pipeline.book }" title="Seed the chapters" @wrote="books.refresh(book)" />
    </details>
  </div>
</template>
