<script setup lang="ts">
import { ref } from "vue";

import { postWrite } from "@/api/outputs";
import { Button } from "@/components/ui/button";
import CommandForm from "@/runs/CommandForm.vue";
import { blank, type Field, fieldsOf, problemsOf, toQuery, type Values } from "@/runs/fields";
import { sent, shownFields, startOf } from "@/runs/runs";
import { WRITE_VIEWS } from "@/runs/specs";
import { specFor } from "@/runs/specs";
import { logged } from "@/stores/console";
import { useRenderedStore } from "@/stores/rendered";

import { type Pill, type RenderFormat, renderAll } from "./renderAll";

const props = defineProps<{ draft: string }>();
const emit = defineEmits<{ rendered: [pills: readonly Pill[]]; cancel: []; busy: [busy: boolean] }>();
const store = useRenderedStore();

const RUN = "POST /api/draft/render" as const;
const view = WRITE_VIEWS.find((each) => each.path === "/api/draft/render")!;
const found = { run: RUN, write: true, view } as const;
const fixed = { input_path: props.draft };
const fields = ref<Field[]>([]);
const values = ref<Values>({});
const problems = ref<Record<string, string>>({});
const pills = ref<readonly Pill[]>([]);
const busy = ref(false);
const form = ref<HTMLElement | null>(null);

async function load(): Promise<void> {
  const shown = shownFields(fieldsOf(await specFor(view.leaf), view), fixed, RUN).filter((field) => field.name !== "output_format");
  fields.value = shown;
  values.value = startOf(shown, blank(shown));
}

function post(_format: RenderFormat, body: Record<string, unknown>): Promise<unknown> {
  const own = Object.fromEntries(Object.entries(body).filter(([name]) => name in view.fields)) as Record<string, string>;
  return logged(view.leaf, postWrite(view, own));
}

async function render(): Promise<void> {
  problems.value = problemsOf(fields.value, values.value);
  if (busy.value || Object.keys(problems.value).length) return;
  busy.value = true;
  emit("busy", true);
  try {
    const done = await renderAll(sent(found, fixed, toQuery(fields.value, values.value)), post, (now) => (pills.value = now));
    // Here, not in the panel: the files are read again even if the form closed mid-run.
    await store.refresh(props.draft);
    emit("rendered", done);
  } finally {
    busy.value = false;
    emit("busy", false);
  }
}

function focus(): void {
  form.value?.querySelector<HTMLElement>("input, select")?.focus();
}

void load();
defineExpose({ focus });
</script>

<template>
  <section ref="form" aria-label="Re-render" data-render-form class="flex flex-col gap-3 rounded-md border p-3" :aria-busy="busy || undefined">
    <p class="text-sm">
      <span class="font-semibold">Re-render</span>
      <span class="text-muted-foreground"> renders PDF, Markdown, LaTeX and Word together.</span>
    </p>
    <p class="text-muted-foreground text-xs">Fragment, Index terms and Omit solutions apply to the LaTeX file only.</p>
    <CommandForm :model-value="values" :fields="fields" :problems="problems" :busy="busy" action="Render" @submit="render" />
    <div class="flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" :disabled="busy" @click="emit('cancel')">Cancel</Button>
      <ul v-if="pills.length" aria-label="Formats rendered" class="flex flex-wrap gap-1 text-xs">
        <li
          v-for="pill in pills"
          :key="pill.format"
          :data-pill="pill.format"
          :data-state="pill.state"
          class="rounded-full border px-2 py-0.5 data-[state=done]:border-green-600 data-[state=failed]:border-red-600 data-[state=running]:border-blue-600"
        >
          <span aria-hidden="true">{{ { waiting: "", running: "… ", done: "✓ ", failed: "✗ " }[pill.state] }}</span>{{ pill.format }}<span class="sr-only">, {{ pill.state }}</span>
          <span v-if="pill.problem" class="block">{{ pill.problem }}</span>
        </li>
      </ul>
    </div>
  </section>
</template>
