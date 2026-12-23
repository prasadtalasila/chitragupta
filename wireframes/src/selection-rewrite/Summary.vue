<script setup lang="ts">
defineProps<{ row: any }>();
</script>
<template>
  <span class="shrink-0 rounded px-1 font-medium" style="background: light-dark(oklch(0.94 0.04 300), oklch(0.33 0.07 300)); color: light-dark(oklch(0.42 0.14 300), oklch(0.88 0.08 300))">{{ row.t ? row.t.action : "selection" }}</span>
  <span class="truncate">{{ row.t ? (row.t.state === "working" ? "The agent is writing…" : row.t.turns.at(-1).text ?? row.t.turns.at(-1).why) : `${row.words} words` }}</span>
</template>
