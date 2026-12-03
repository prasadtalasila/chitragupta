<script setup lang="ts">
import type { DriftEntry } from "@/api/generated/draft/dossier/status";

import { findingsLine } from "./findings";

defineProps<{ entry: DriftEntry }>();
</script>

<template>
  <li class="flex flex-col border-b py-2 last:border-b-0">
    <span class="font-medium">{{ entry.name }}<span v-if="entry.draft === null" class="text-muted-foreground font-normal"> (draft missing)</span></span>
    <span class="text-muted-foreground text-xs">{{ findingsLine(entry) }}</span>
  </li>
</template>
