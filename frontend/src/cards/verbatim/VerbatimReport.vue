<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { VERBATIM } from "./context";
import { unchecked } from "./status";

const verbatim = inject(VERBATIM)!;
const found = computed(() => verbatim.payload);
const changed = computed(() => found.value!.restatements.changed);
</script>

<template>
  <p v-if="found?.note" data-verbatim-note>{{ found.note }}</p>
  <div v-else data-verbatim-report class="flex flex-wrap items-center gap-1.5">
    <template v-if="found">
      <div class="flex min-w-48 flex-1 flex-col gap-1">
        <p>Copied wording re-checks after each save · restatements {{ unchecked(found) ? "not checked" : "checked by the last full run" }}</p>
        <p v-if="changed">{{ changed }} {{ changed === 1 ? "restatement no longer matches" : "restatements no longer match" }} the draft.</p>
        <p v-for="(tier, index) in found.restatements.not_run" :key="index" class="text-muted-foreground wrap-anywhere">{{ tier.reason }}</p>
        <p v-for="(said, index) in found.notes" :key="`note-${index}`" class="text-muted-foreground wrap-anywhere">{{ said }}</p>
      </div>
      <template v-if="verbatim.running">
        <span role="status" class="text-muted-foreground">the full run is going in the background…</span>
        <Button size="xs" variant="outline" class="ms-auto" data-stop @click="verbatim.halt()">Stop</Button>
      </template>
      <Button v-else size="xs" variant="outline" class="ms-auto" data-run @click="verbatim.asking = true">Run verbatim…</Button>
    </template>
    <p v-else-if="!verbatim.unread" role="status">checking the wording…</p>
  </div>
</template>
