<script setup lang="ts">
import { nextTick, onMounted, ref } from "vue";

import { Button } from "@/components/ui/button";
import CommandForm from "@/runs/CommandForm.vue";
import { blank, type Field, fieldsOf, problemsOf, type Query, toQuery, type Values } from "@/runs/fields";
import { shownFields, startOf } from "@/runs/runs";
import { specFor, writeView } from "@/runs/specs";

import type { Typed } from "./renders";

// `typed`: what a run that failed was given. `refused`: the server's words for a field of it.
const props = defineProps<{ typed: Values | null; refused: Readonly<Record<string, string>> }>();
const emit = defineEmits<{ render: [options: Query, typed: Typed]; cancel: [] }>();

const RUN = "POST /api/draft/render" as const;
const NOT_ASKED = ["input_path", "output_format"];
const view = writeView("/api/draft/render");
const fields = ref<Field[]>([]);
const values = ref<Values>({});
const problems = ref<Record<string, string>>({ ...props.refused });
const form = ref<HTMLElement | null>(null);

function refusals(): Record<string, string> {
  const found = problemsOf(fields.value, values.value);
  if (values.value.omit_solutions && !values.value.fragment) found.omit_solutions = "Omit solutions needs Fragment: turn that on too.";
  return found;
}

// The first field with a problem, else the first.
async function focus(): Promise<void> {
  await nextTick();
  const wrong = fields.value.find((field) => problems.value[field.name]);
  form.value?.querySelector<HTMLElement>(wrong ? `[data-field="${wrong.name}"] input` : "input, select")?.focus();
}

function render(): void {
  problems.value = refusals();
  if (Object.keys(problems.value).length) return void focus();
  emit("render", toQuery(fields.value, values.value), { fields: fields.value, values: { ...values.value } });
}

onMounted(async () => {
  const shown = shownFields(fieldsOf(await specFor(view.leaf), view), {}, RUN).filter((field) => !NOT_ASKED.includes(field.name));
  fields.value = shown;
  values.value = { ...startOf(shown, blank(shown)), ...props.typed };
  await focus();
});
</script>

<template>
  <section ref="form" aria-label="Customize the render" data-render-form class="flex flex-col gap-3 rounded-md border p-3">
    <p class="text-sm">
      <span class="font-semibold">Customize</span>
      <span class="text-muted-foreground"> · PDF, Markdown, LaTeX and Word are rendered together. A field left empty keeps its default.</span>
    </p>
    <p class="text-muted-foreground text-xs">Fragment, Index terms and Omit solutions apply to the LaTeX file only.</p>
    <CommandForm :model-value="values" :fields="fields" :problems="problems" :busy="false" action="Render" @submit="render" />
    <div><Button data-render-cancel variant="outline" size="sm" @click="emit('cancel')">Cancel</Button></div>
  </section>
</template>
