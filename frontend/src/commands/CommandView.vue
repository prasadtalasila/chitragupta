<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { Refusal } from "@/api/client";
import { getView, type Payload } from "@/api/commands";
import { postWrite } from "@/api/outputs";
import { confirmThen } from "@/authored/confirm";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { filesOf } from "@/outputs/files";
import OutputFiles from "@/outputs/OutputFiles.vue";
import { useConnectionStore } from "@/stores/connection";
import { logged } from "@/stores/console";
import { isWrite, nameOf, type View } from "@/stores/commands";

import CommandForm from "./CommandForm.vue";
import { type Field, fieldsOf, fromQuery, placed, problemsOf, type Query, toQuery, type Values } from "./fields";
import PayloadReport from "./PayloadReport.vue";
import { specFor, WRITE_VIEWS } from "./specs";

type Outcome = "idle" | "ready" | "refused" | "offline";

// The screen keys this by the view's path, so a view is loaded once per instance.
const props = defineProps<{ view: View; query: Record<string, unknown> }>();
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
const files = ref<string[]>([]);
// A read view's writes, each a second button sending the values its route takes; a write view runs itself.
const beside = computed(() => (isWrite(props.view) ? [] : WRITE_VIEWS.filter((write) => write.beside && write.leaf === props.view.leaf)));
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
    const found = placed(error.detail, fields.value, values.value);
    if (found) {
      problems.value = found;
      outcome.value = "idle";
      return;
    }
  }
  const said = loadProblem(error, "list");
  outcome.value = said === null ? "offline" : "refused";
  problem.value = said ?? "";
}

// Null: a tier-4 write the person cancelled in its confirmation.
async function ask(target: View, query: Query): Promise<Payload | null> {
  if (!isWrite(target)) return logged(target.leaf, getView(target, query));
  const body = Object.fromEntries(Object.entries(query).filter(([name]) => name in target.fields));
  if (!target.confirm) return logged(target.leaf, postWrite(target, body));
  const result = await confirmThen(target.path, body, { action: target.label });
  return result && result.payload;
}

async function run(target: View = props.view): Promise<void> {
  if (busy.value) return;
  problems.value = problemsOf(fields.value, values.value);
  if (Object.keys(problems.value).length) return;
  const query = toQuery(fields.value, values.value);
  const sent = JSON.stringify(query);
  busy.value = true;
  let answer: { payload: Payload | null } | { error: unknown };
  try {
    answer = { payload: await ask(target, query) };
  } catch (error) {
    answer = { error };
  }
  busy.value = false;
  // An answer for values no longer in the form is dropped.
  if (asked.value !== sent) return;
  if ("error" in answer) return refuse(answer.error);
  if (answer.payload === null) return;
  payload.value = answer.payload;
  files.value = isWrite(target) ? filesOf(answer.payload, target.files) : [];
  outcome.value = "ready";
}

defineExpose({ run });
</script>

<template>
  <section class="flex flex-col gap-4" :aria-label="nameOf(view)" :aria-busy="busy || undefined">
    <header class="flex flex-col gap-1">
      <h2 class="font-mono font-semibold">{{ nameOf(view) }}</h2>
      <p class="text-muted-foreground text-sm">{{ help }}</p>
    </header>
    <CommandForm :model-value="values" :fields="fields" :problems="problems" :busy="busy" :action="isWrite(view) ? view.label : 'Run'" @submit="run()" />
    <div v-if="beside.length" class="flex flex-wrap gap-2">
      <Button v-for="write in beside" :key="write.path" variant="outline" :data-write="write.path" :disabled="busy" @click="run(write)">{{ write.label }}</Button>
    </div>
    <p v-if="offline" role="status" class="text-sm">The server is not answering.</p>
    <p v-if="busy" role="status" class="text-muted-foreground text-sm">Running…</p>
    <p v-else-if="outcome === 'refused'" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p v-else-if="outcome === 'idle'" class="text-muted-foreground text-sm">Nothing has run yet.</p>
    <PayloadReport v-if="outcome === 'ready'" :payload="payload!" :class="busy && 'opacity-60'" />
    <OutputFiles v-if="outcome === 'ready' && files.length" :files="files" />
  </section>
</template>
