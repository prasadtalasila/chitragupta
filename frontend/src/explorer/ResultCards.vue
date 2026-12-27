<script setup lang="ts">
import { useExplorer } from "@/composables/useExplorer";
import { statusWord } from "@/corpus/labels";

const { explorer, open } = useExplorer();
</script>

<template>
  <ul aria-label="Papers" class="flex flex-col gap-2">
    <li v-for="row in explorer.rows" :key="row.citekey">
      <button
        type="button"
        :data-citekey="row.citekey"
        :aria-current="row.citekey === explorer.query.sel || undefined"
        :data-view-focus="row.citekey === explorer.query.sel || undefined"
        class="hover:bg-accent group flex w-full flex-col items-start gap-0.5 rounded-md border p-3 text-start"
        @click="open(row.citekey)"
      >
        <span class="font-medium">{{ row.title ?? row.citekey }}</span>
        <span class="text-muted-foreground group-hover:text-accent-foreground text-xs">{{ row.authors.join(", ") }}</span>
        <span class="text-muted-foreground group-hover:text-accent-foreground font-mono text-xs">{{ row.citekey }}<template v-if="row.year !== null"> · {{ row.year }}</template> · {{ statusWord(row.status) }}</span>
      </button>
    </li>
  </ul>
</template>
