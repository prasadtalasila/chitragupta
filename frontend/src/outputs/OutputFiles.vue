<script setup lang="ts">
import { ref } from "vue";

import { getOutput } from "@/api/outputs";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";

import { isPdf, nameOf, open, save } from "./files";

defineProps<{ files: readonly string[] }>();

const busy = ref<string | null>(null);
const problem = ref("");

async function fetched(path: string, use: (blob: Blob) => void): Promise<void> {
  if (busy.value) return;
  busy.value = path;
  problem.value = "";
  try {
    use(await getOutput(path));
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? "The server is not answering.";
  } finally {
    busy.value = null;
  }
}

function download(path: string): Promise<void> {
  return fetched(path, (blob) => save(blob, nameOf(path), document, URL));
}

function view(path: string): Promise<void> {
  return fetched(path, (blob) => open(blob, window, URL));
}
</script>

<template>
  <div class="flex flex-col gap-2 text-sm">
    <ul aria-label="Files written" class="flex flex-col gap-2">
      <li v-for="path in files" :key="path" :data-file="path" class="flex flex-wrap items-center gap-2">
        <span class="min-w-0 flex-1 break-all font-mono text-xs">{{ nameOf(path) }}</span>
        <Button variant="outline" size="sm" :aria-label="`Download ${nameOf(path)}`" :aria-busy="busy === path || undefined" @click="download(path)">Download</Button>
        <Button v-if="isPdf(path)" variant="outline" size="sm" :aria-label="`Open ${nameOf(path)}`" @click="view(path)">Open</Button>
      </li>
    </ul>
    <p v-if="problem" role="alert">{{ problem }}</p>
  </div>
</template>
