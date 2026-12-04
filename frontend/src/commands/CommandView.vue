<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { Refusal } from "@/api/client";
import { getView, type Payload } from "@/api/commands";
import { loadProblem } from "@/api/problems";
import { useConnectionStore } from "@/stores/connection";

import CommandForm from "./CommandForm.vue";
import { type Field, fieldsOf, fromQuery, namedField, problemsOf, type Query, toQuery, type Values } from "./fields";
import PayloadReport from "./PayloadReport.vue";
import { type ReadView, specFor } from "./specs";

type Outcome = "idle" | "ready" | "refused" | "offline";

// The screen keys this by the view's path, so a view is loaded once per instance.
const props = defineProps<{ view: ReadView; query: Record<string, unknown> }>();
const emit = defineEmits<{ change: [query: Query] }>();

const connection = useConnectionStore();
const help = ref("");
const fields = ref<Field[]>([]);
const values = ref<Values>({});
const problems = ref<Record<string, string>>({});
const busy = ref(false);
const outcome = ref<Outcome>("idle");
const problem = ref("");
const payload = ref<Payload | null>(null);
const offline = computed(() => connection.link === "offline" || outcome.value === "offline");

const asked = computed(() => JSON.stringify(toQuery(fields.value, values.value)));

void specFor(props.view.leaf).then((spec) => {
  help.value = spec.help;
  fields.value = fieldsOf(spec, props.view);
  values.value = fromQuery(fields.value, props.query);
});

// Only an edit is a change: filling the form from the query is not.
watch(values, (now, before) => {
  if (now === before) emit("change", toQuery(fields.value, now));
}, { deep: true });

function refuse(error: unknown): void {
  if (error instanceof Refusal && error.code === "422") {
    const named = namedField(error.detail, fields.value, values.value);
    if (named) {
      problems.value = { [named]: error.detail };
      outcome.value = "idle";
      return;
    }
  }
  const said = loadProblem(error, "list");
  outcome.value = said === null ? "offline" : "refused";
  problem.value = said ?? "";
}

async function run(): Promise<void> {
  if (busy.value) return;
  problems.value = problemsOf(fields.value, values.value);
  if (Object.keys(problems.value).length) return;
  const query = toQuery(fields.value, values.value);
  const sent = JSON.stringify(query);
  busy.value = true;
  let answer: { payload: Payload } | { error: unknown };
  try {
    answer = { payload: await getView(props.view, query) };
  } catch (error) {
    answer = { error };
  }
  busy.value = false;
  // An answer for values no longer in the form is dropped.
  if (asked.value !== sent) return;
  if ("error" in answer) return refuse(answer.error);
  payload.value = answer.payload;
  outcome.value = "ready";
}
</script>

<template>
  <section class="flex flex-col gap-4" :aria-label="view.leaf" :aria-busy="busy || undefined">
    <header class="flex flex-col gap-1">
      <h2 class="font-mono font-semibold">{{ view.leaf }}</h2>
      <p class="text-muted-foreground text-sm">{{ help }}</p>
    </header>
    <CommandForm :model-value="values" :fields="fields" :problems="problems" :busy="busy" @submit="run" />
    <p v-if="offline" role="status" class="text-sm">The server is not answering.</p>
    <p v-if="busy" role="status" class="text-muted-foreground text-sm">Running…</p>
    <p v-else-if="outcome === 'refused'" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p v-else-if="outcome === 'idle'" class="text-muted-foreground text-sm">Nothing has run yet.</p>
    <PayloadReport v-if="outcome === 'ready'" :payload="payload!" :class="busy && 'opacity-60'" />
  </section>
</template>
