<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { READER } from "./context";
import { aged, partSays, STALE } from "./labels";

const reader = inject(READER)!;
const why = computed(() => reader.now?.why);
</script>

<template>
  <div v-if="reader.payload" data-reader-report class="flex flex-col gap-1.5 wrap-anywhere">
    <label v-if="reader.states.length > 1" class="flex flex-wrap items-center gap-1.5">
      Read by
      <select data-reader-pick :value="reader.now!.card" class="border-input bg-background min-w-0 rounded-md border p-1" @change="reader.picked = ($event.target as HTMLSelectElement).value">
        <option v-for="one in reader.states" :key="one.card" :value="one.card">{{ reader.title(one.card) }}, {{ aged(one) }}</option>
      </select>
    </label>
    <p v-if="reader.parts.length">Read: {{ reader.parts.map(partSays).join("; ") }}.</p>
    <p v-if="why" data-stale>Out of date: {{ STALE[why] }}. Read as… reads it again.</p>
    <p v-for="note in reader.payload.notes" :key="note" class="text-muted-foreground">{{ note }}</p>
    <template v-if="reader.payload.glossary.length">
      <p class="font-medium">Terms an earlier chapter explains and its glossary lacks</p>
      <ul class="flex flex-col gap-1.5">
        <li v-for="line in reader.payload.glossary" :key="`${line.unit}:${line.term}`" data-glossary-line class="flex flex-wrap items-center gap-1.5">
          <span class="min-w-48 flex-1"><strong>{{ line.term }}</strong>, for {{ line.title }}: {{ line.definition }}</span>
          <Button size="xs" variant="outline" @click="reader.addLine(line)">Ask agent to add</Button>
        </li>
      </ul>
    </template>
  </div>
  <p v-else-if="reader.known" data-reader-none>No reader has read this draft yet. Read as…, above the text in Edit view, asks for a reading.</p>
  <p v-else-if="!reader.unread" role="status">reading the report…</p>
</template>
