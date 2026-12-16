<script setup lang="ts">
import { computed, inject } from "vue";

import { UNCITED } from "./context";

const REPORT = { current: "up to date", stale: "older than the draft", missing: "not filed yet" };
const uncited = inject(UNCITED)!;
const found = computed(() => uncited.payload);
</script>

<template>
  <div data-uncited-header class="flex flex-col gap-1 text-xs">
    <p v-if="found?.note" data-uncited-note class="bg-muted/60 rounded px-1.5 py-1">{{ found.note }}</p>
    <p v-else-if="found" data-uncited-report>
      Uncited report: {{ REPORT[found.report] }}<span v-if="uncited.refiling || found.refile_running" role="status"> · re-checking…</span>
    </p>
    <p v-if="uncited.problem" role="alert" class="text-destructive">{{ uncited.problem }}</p>
    <p v-if="uncited.accepted" role="status" data-uncited-toast class="bg-foreground text-background self-end rounded-md px-2 py-1">
      Accepted the uncited sentence at line {{ uncited.accepted.line }} ·
      <button type="button" class="underline underline-offset-2" :disabled="uncited.busy" @click="uncited.undo()">Undo</button>
    </p>
  </div>
</template>
