<script setup lang="ts">
import { ref } from "vue";

import { postWrite } from "@/api/outputs";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import OutputFiles from "@/outputs/OutputFiles.vue";
import { writeView } from "@/runs/specs";
import { logged, OFFLINE } from "@/stores/console";

const props = defineProps<{ label: string; origins?: string; minPapers: number }>();
const busy = ref(false);
const problem = ref("");
const file = ref<string | null>(null);

async function save(): Promise<void> {
  const slug = props.label.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-");
  const out = `content/rendered/topic-overview-${slug}.md`;
  const body = { phrase: [props.label], out, ...(props.origins && { origins: props.origins }), ...(props.minPapers > 1 && { min_papers: props.minPapers }) };
  busy.value = true;
  problem.value = "";
  file.value = null;
  try {
    const payload = await logged("corpus discover", postWrite(writeView("/api/corpus/discover/out"), body), { open: false });
    if (payload.out_error) problem.value = String(payload.out_error);
    else file.value = out;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Button variant="outline" size="sm" :disabled="busy" @click="save">Save as Markdown</Button>
  <p v-if="problem" role="alert" data-save-problem class="text-destructive basis-full text-sm">{{ problem }}</p>
  <OutputFiles v-if="file" :files="[file]" class="basis-full" />
</template>
