<script setup lang="ts">
import { LABELS } from "./files";
import type { Pill } from "./renderAll";

defineProps<{ pills: readonly Pill[] }>();
const SIGNS = { waiting: "", running: "… ", done: "✓ ", failed: "✗ " } as const;
</script>

<template>
  <div data-render-progress class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
    <strong>Rendering</strong>
    <ul aria-label="Formats" class="flex flex-wrap gap-x-3 gap-y-1">
      <li
        v-for="pill in pills"
        :key="pill.format"
        :data-pill="pill.format"
        :data-state="pill.state"
        class="data-[state=waiting]:text-muted-foreground data-[state=done]:text-green-800 data-[state=failed]:text-destructive dark:data-[state=done]:text-green-300"
      >
        <span v-if="SIGNS[pill.state]" aria-hidden="true">{{ SIGNS[pill.state] }}</span>{{ LABELS[pill.format] }}<span class="sr-only">, {{ pill.state }}</span>
      </li>
    </ul>
  </div>
</template>
