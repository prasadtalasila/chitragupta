<script setup lang="ts">
import { computed } from "vue";

import { useCorpusStore } from "@/stores/corpus";
import { useSearchStore } from "@/stores/search";

const corpus = useCorpusStore();
const search = useSearchStore();
const count = computed(() => (search.active && search.count) || corpus.count);
</script>

<template>
  <p v-if="count" data-corpus-count class="text-muted-foreground ml-auto text-xs">{{ count }}</p>
</template>
