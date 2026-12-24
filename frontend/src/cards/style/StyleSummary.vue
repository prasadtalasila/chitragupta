<script setup lang="ts">
import type { Level } from "@/editor/findings";

import type { StyleRow } from "./context";

const TAGS: Record<Level, string> = {
  error: "border-destructive text-destructive border",
  warning: "bg-rejected text-rejected-foreground",
  suggestion: "bg-kept text-kept-foreground",
};

defineProps<{ row: StyleRow }>();
</script>

<template>
  <span :class="['rounded px-1 font-medium', TAGS[row.finding.level]]">{{ row.finding.level }}</span>
  <span class="truncate font-semibold">{{ row.finding.rule.split(".").pop() }}</span>
  <span class="text-muted-foreground ms-auto shrink-0">{{ row.line < 1 ? "whole draft" : `line ${row.line}` }}</span>
</template>
