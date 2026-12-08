<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";

import { statusWord } from "@/corpus/labels";
import { useExplorerStore } from "@/stores/explorer";

const explorer = useExplorerStore();
const route = useRoute();
const router = useRouter();

// The details fill the Corpus tab, pushed so Back closes them too.
function show(citekey: string): void {
  void router.push({ query: { ...route.query, sel: citekey, view: "detail" } });
}
</script>

<template>
  <ul aria-label="Papers" class="flex flex-col gap-2">
    <li v-for="row in explorer.rows" :key="row.citekey">
      <button
        type="button"
        :data-citekey="row.citekey"
        :aria-current="row.citekey === explorer.query.sel || undefined"
        class="hover:bg-accent group flex w-full flex-col items-start gap-0.5 rounded-md border p-3 text-start"
        @click="show(row.citekey)"
      >
        <span class="font-medium">{{ row.title ?? row.citekey }}</span>
        <span class="text-muted-foreground group-hover:text-accent-foreground text-xs">{{ row.authors.join(", ") }}</span>
        <span class="text-muted-foreground group-hover:text-accent-foreground font-mono text-xs">{{ row.citekey }}<template v-if="row.year !== null"> · {{ row.year }}</template> · {{ statusWord(row.status) }}</span>
      </button>
    </li>
  </ul>
</template>
