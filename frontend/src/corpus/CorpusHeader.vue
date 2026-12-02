<script setup lang="ts">
import { useCorpusStore } from "@/stores/corpus";

const corpus = useCorpusStore();
</script>

<template>
  <p v-if="corpus.count" data-corpus-count class="text-muted-foreground ml-auto text-xs">{{ corpus.count }}</p>
</template>
