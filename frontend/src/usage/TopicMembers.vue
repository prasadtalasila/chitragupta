<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { TopicRow } from "@/api/generated/draft/dossier/discover";

import DraftName from "./DraftName.vue";
import { draftOpen, usageOf } from "./links";

defineProps<{ rows: TopicRow[]; usage: string }>();

const CHIP = "rounded-full px-2 py-0.5 text-xs";
</script>

<template>
  <ul class="flex flex-col gap-2" aria-label="Papers in the topic">
    <li v-for="row in rows" :key="row.citekey" data-member class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <RouterLink :to="usageOf(row.citekey)" data-citekey class="font-mono text-xs underline-offset-4 hover:underline">{{ row.citekey }}</RouterLink>
      <span data-score class="text-muted-foreground text-xs">{{ row.score.toFixed(2) }}</span>
      <span class="flex flex-wrap gap-1.5">
        <DraftName v-for="use in row.kept" :key="`kept-${use.draft}`" :draft="use.draft" :path="use.path" :to="draftOpen(use.draft, usage, row.citekey)" data-verdict="kept" :class="CHIP" class="bg-kept text-kept-foreground" />
        <DraftName v-for="use in row.rejected" :key="`rejected-${use.draft}`" :draft="use.draft" :path="use.path" :to="draftOpen(use.draft, usage, row.citekey)" data-verdict="rejected" :class="CHIP" class="bg-rejected text-rejected-foreground">{{ use.draft }} (rejected)</DraftName>
      </span>
    </li>
  </ul>
</template>
