<script setup lang="ts">
import { computed } from "vue";

import type { DossierDiscoverPayload, FindRow } from "@/api/generated/draft/dossier/discover";

import DraftName from "./DraftName.vue";
import { draftOpen } from "./links";

const props = defineProps<{ answer: DossierDiscoverPayload; usage: string }>();
const rows = computed(() => props.answer.rows as FindRow[]);
</script>

<template>
  <ul class="flex flex-col gap-3" data-layout="find" data-usage-find aria-label="Dossier entries with the wording">
    <li v-for="(row, index) in rows" :key="index" class="border-border flex flex-col gap-1 rounded-lg border p-3 text-sm">
      <div class="flex flex-wrap items-center gap-2">
        <DraftName :draft="row.draft" :path="row.path" :to="draftOpen(row.draft, usage, row.citekey)" />
        <span class="text-muted-foreground font-mono text-xs">{{ row.citekey }}</span>
        <span class="text-muted-foreground text-xs">{{ row.kind }}</span>
      </div>
      <p class="break-words">{{ row.body }}</p>
    </li>
  </ul>
</template>
