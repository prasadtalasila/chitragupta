<script setup lang="ts">
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useCorpusStore } from "@/stores/corpus";
import { useSearchStore } from "@/stores/search";

import { statusWord } from "./labels";

const corpus = useCorpusStore();
const search = useSearchStore();

function choose(event: Event): void {
  void corpus.setStatus((event.target as HTMLSelectElement).value || null);
}
</script>

<!-- The statuses and counts are the summary's; the page sends one and the server lists. -->
<!-- A search ranks parsed rows alone, so while one is active the status is Parsed and cannot change. -->
<template>
  <div v-if="search.active" class="flex items-center gap-1 text-xs">
    <span id="corpus-status-label">Status</span>
    <UnavailableButton why="Search covers parsed papers only" aria-labelledby="corpus-status-label corpus-status-parsed">
      <span id="corpus-status-parsed">{{ statusWord("parsed") }}</span>
    </UnavailableButton>
  </div>
  <label v-else class="flex items-center gap-1 text-xs">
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
