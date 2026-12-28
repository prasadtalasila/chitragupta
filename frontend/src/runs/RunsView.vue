<script setup lang="ts">
import { computed, nextTick, ref } from "vue";

import { Refusal } from "@/api/client";
import { getView, type Payload } from "@/api/commands";
import { getOutput, postWrite } from "@/api/outputs";
import { loadProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import ToggleButton from "@/components/ToggleButton.vue";
import { filesOf, isPdf, nameOf } from "@/outputs/files";
import OutputFiles from "@/outputs/OutputFiles.vue";
import { logged } from "@/stores/console";
import type { Run } from "@/workspace/catalogue";

import CommandForm from "./CommandForm.vue";
import { blank, type Field, fieldsOf, placed, problemsOf, toQuery, type Values } from "./fields";
import { type Fixed, isText, labelFor, needsForm, type Resolved, resolve, sent, shownFields, startOf } from "./runs";
import { specFor } from "./specs";

// `askFirst`: a command with options shows them before it runs, not after. `labels`: this page's own words for a command.
// `file`: this page's own way to run a write that asks for no confirmation, for a run that outlives this view.
const props = withDefaults(defineProps<{ runs: readonly Run[]; fixed: Fixed; title: string; preset?: Record<string, string>; askFirst?: boolean; labels?: Readonly<Partial<Record<Run, string>>>; file?: (run: Run, body: Record<string, string | string[]>) => Promise<Payload | null> }>(), { preset: () => ({}), labels: () => ({}), file: undefined });
const emit = defineEmits<{ wrote: [] }>();

const resolved = computed(() => props.runs.map(resolve));
const single = computed(() => resolved.value.length === 1);
const chosen = ref<Resolved | null>(null);
const fields = ref<Field[]>([]);
const values = ref<Values>({});
const problems = ref<Record<string, string>>({});
const busy = ref(false);
const problem = ref("");
const files = ref<string[]>([]);
const shownText = ref<string | null>(null);
const form = ref<HTMLElement | null>(null);
const wordsFor = (found: Resolved) => props.labels[found.run] ?? labelFor(found);

async function load(found: Resolved): Promise<Field[]> {
  const shown = shownFields(fieldsOf(await specFor(found.view.leaf), found.view), props.fixed, found.run);
  chosen.value = found;
  fields.value = shown;
  const given = Object.fromEntries(Object.entries(props.preset).filter(([name]) => shown.some((field) => field.name === name)));
  values.value = { ...startOf(shown, blank(shown)), ...given };
  problems.value = {};
  return shown;
}

async function choose(found: Resolved): Promise<void> {
  if (busy.value) return;
  const shown = await load(found);
  if (!needsForm(shown) && !(props.askFirst && shown.length)) return run();
  await nextTick();
  form.value?.querySelector<HTMLElement>("input, select")?.focus();
}

async function ask(found: Resolved, body: Record<string, string | string[]>): Promise<Payload | null> {
  if (!found.write) return logged(found.view.leaf, getView(found.view, body));
  const own = Object.fromEntries(Object.entries(body).filter(([name]) => name in found.view.fields));
  if (props.file) return props.file(found.run, own);
  if (!found.view.confirm) return logged(found.view.leaf, postWrite(found.view, own));
  const result = await confirmThen(found.view.path, own, { action: found.view.label });
  return result && result.payload;
}

async function opened(path: string): Promise<void> {
  shownText.value = isText(path) ? await (await getOutput(path)).text() : null;
}

function refused(error: unknown): void {
  if (error instanceof Refusal && error.code === "422") {
    const found = placed(error.detail, fields.value, values.value);
    if (found) {
      problems.value = found;
      return;
    }
  }
  problem.value = loadProblem(error, "list") ?? "The server is not answering.";
}

async function run(): Promise<void> {
  const found = chosen.value!;
  problems.value = problemsOf(fields.value, values.value);
  if (busy.value || Object.keys(problems.value).length) return;
  busy.value = true;
  problem.value = "";
  try {
    const payload = await ask(found, sent(found, props.fixed, toQuery(fields.value, values.value)));
    if (payload && found.write) {
      files.value = filesOf(payload, found.view.files);
      shownText.value = null;
      emit("wrote");
      if (files.value.length) await opened(files.value[0]!);
    }
  } catch (error) {
    refused(error);
  } finally {
    busy.value = false;
  }
}

if (single.value) void load(resolved.value[0]!);

defineExpose({ choose });
</script>

<template>
  <section class="flex flex-col gap-3" :aria-label="title" :aria-busy="busy || undefined">
    <div v-if="!single" role="group" :aria-label="`${title} commands`" class="flex flex-wrap gap-2">
      <ToggleButton
        v-for="found in resolved"
        :key="found.run"
        :pressed="chosen?.run === found.run"
        :data-run="found.run"
        class="aria-disabled:opacity-50"
        :aria-disabled="busy || undefined"
        @click="choose(found)"
      >{{ wordsFor(found) }}</ToggleButton>
    </div>
    <div v-if="chosen" ref="form" data-run-form :data-for="chosen.run">
      <CommandForm
        :model-value="values"
        :fields="fields"
        :problems="problems"
        :busy="busy"
        :action="wordsFor(chosen)"
        :draft="typeof fixed.draft === 'string' ? fixed.draft : undefined"
        @submit="run"
      />
    </div>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <template v-if="files.length">
      <OutputFiles :files="files" />
      <section v-if="shownText !== null" :aria-label="nameOf(files[0]!)" data-run-file class="rounded-md border">
        <pre class="max-h-[60vh] overflow-auto p-3 text-xs whitespace-pre-wrap" tabindex="0">{{ shownText }}</pre>
      </section>
      <p v-else-if="isPdf(files[0]!)" class="text-muted-foreground text-xs">Open shows the PDF in a new tab.</p>
    </template>
  </section>
</template>
