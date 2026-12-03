<script setup lang="ts">
import MarkedText from "@/search/MarkedText.vue";
import { matches } from "@/search/matches";
import { useSearchStore } from "@/stores/search";

import { statusWord } from "./labels";
import { type DisplayRow, headingOf } from "./rows";

defineProps<{ row: DisplayRow; active: boolean; open: boolean }>();
const search = useSearchStore();
</script>

<!-- An option holds no control, which a listbox option may not. One line from 320px of list, two below. -->
<template>
  <div
    role="option"
    :aria-selected="active"
    :aria-current="open || undefined"
    class="cursor-pointer border-b border-l-4 px-2 py-2"
    :class="[open ? 'border-l-primary' : 'border-l-transparent', active && 'group-focus-visible:outline-2 group-focus-visible:-outline-offset-2 group-focus-visible:outline-foreground']"
  >
    <!-- The spaces between the spans are the accessible name's word breaks; flex layout ignores them. -->
    <div class="flex flex-wrap items-baseline gap-x-2 @min-[320px]:flex-nowrap">
      <span class="w-full truncate @min-[320px]:order-2 @min-[320px]:w-auto @min-[320px]:min-w-0 @min-[320px]:flex-1">{{ headingOf(row) }}</span> <span
        v-if="row.title !== null"
        class="text-muted-foreground shrink-0 font-mono text-xs @min-[320px]:order-1"
      >{{ row.citekey }}</span> <span
        v-if="row.year !== null"
        class="text-muted-foreground shrink-0 text-xs @min-[320px]:order-3"
      >{{ row.year }}</span> <span
        v-if="row.status !== null"
        data-status
        class="bg-muted shrink-0 rounded-sm border px-1.5 text-xs @min-[320px]:order-4"
        :class="row.status === 'parse_failed' && 'border-destructive'"
      >{{ statusWord(row.status) }}</span>
    </div>
    <p v-if="row.snippet !== null" class="text-muted-foreground mt-1 line-clamp-3 text-xs"><MarkedText :text="row.snippet" :spans="matches(row.snippet, search.terms)" /></p>
  </div>
</template>
