<script setup lang="ts">
import { useCorpusStore } from "@/stores/corpus";

import { statusWord } from "./labels";

const corpus = useCorpusStore();

function choose(event: Event): void {
  void corpus.setStatus((event.target as HTMLSelectElement).value || null);
}
</script>

<!-- The statuses and counts are the summary's; the page sends one and the server lists. -->
<template>
  <label class="flex items-center gap-1 text-xs">
    Status
    <select
      class="border-input bg-background h-8 rounded-md border px-2 text-sm"
      :value="corpus.status ?? ''"
      @change="choose"
    >
      <option value="">All ({{ corpus.summary?.total }})</option>
      <option v-for="[status, count] in corpus.statuses" :key="status" :value="status">
        {{ statusWord(status) }} ({{ count }})
      </option>
    </select>
  </label>
</template>
