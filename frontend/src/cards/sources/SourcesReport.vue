<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { SOURCES } from "./context";
import { ageOf } from "./labels";

const sources = inject(SOURCES)!;
const found = computed(() => sources.payload);
const unchecked = computed(() => !found.value || found.value.provenance_report === "missing");
const report = computed(() => {
  const payload = found.value!;
  if (payload.support_modified === null) return "Support report: none yet";
  return `Support report: ${ageOf(payload.support_modified, Date.now())}, ${payload.changed_since_support} sentences changed since`;
});
</script>

<template>
  <div data-sources-report class="flex flex-wrap items-center gap-1.5">
    <p v-if="unchecked && sources.checking" role="status">checking sources…</p>
    <template v-else-if="found">
      <span data-support-report>{{ report }}</span>
      <template v-if="sources.running">
        <span role="status" class="text-muted-foreground">· support is running in the background…</span>
        <Button size="xs" variant="outline" class="ms-auto" data-stop @click="sources.halt()">Stop</Button>
      </template>
      <Button v-else size="xs" variant="outline" class="ms-auto" data-run @click="sources.asking = true">Run support…</Button>
    </template>
  </div>
</template>
