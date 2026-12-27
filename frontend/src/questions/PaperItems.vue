<script setup lang="ts">
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import PaperLink from "@/topics/PaperLink.vue";

defineProps<{ papers: readonly { citekey: string; title?: string | null }[] }>();
const ledger = useLedgerTitlesStore();
</script>

<template>
  <ul class="flex flex-col gap-2 text-sm">
    <li v-for="paper in papers" :key="paper.citekey" class="min-w-0 break-words">
      <PaperLink :citekey="paper.citekey" :title="paper.title ?? ledger.titles[paper.citekey]" />
    </li>
  </ul>
</template>
