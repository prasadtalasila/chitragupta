<script setup lang="ts">
import { computed } from "vue";

import type { Payload } from "@/api/commands";
import { Button } from "@/components/ui/button";
import { useShellStore } from "@/stores/shell";

import { reportOf } from "./report";
import ReportNode from "./report/ReportNode.vue";

const props = defineProps<{ payload: Payload }>();
const shell = useShellStore();
const report = computed(() => reportOf(props.payload));

async function copy(command: string): Promise<void> {
  shell.said = "";
  await navigator.clipboard.writeText(command);
  shell.said = "Copied the command";
}
</script>

<template>
  <div class="flex flex-col gap-4 text-sm">
    <p v-if="report.empty" role="status" class="text-muted-foreground">Nothing to report</p>
    <ReportNode v-else :node="report.body" />
    <ul v-if="report.notes.length" aria-label="Notes" class="flex flex-col gap-1 border-t pt-2">
      <li v-for="(note, index) in report.notes" :key="index" class="break-words">{{ note }}</li>
    </ul>
    <details v-if="report.command" class="rounded-md border p-2">
      <summary class="cursor-pointer font-medium">Command</summary>
      <div class="mt-2 flex items-start gap-2">
        <code class="min-w-0 flex-1 text-xs break-all">{{ report.command }}</code>
        <Button variant="ghost" size="sm" aria-label="Copy the command" @click="copy(report.command)">Copy</Button>
      </div>
    </details>
  </div>
</template>
