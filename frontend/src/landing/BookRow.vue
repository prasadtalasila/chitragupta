<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { BookEntry } from "@/api/generated/draft/spec/status";

defineProps<{ entry: BookEntry }>();
</script>

<!-- A book binds nothing: the book track is outside the draft scope. -->
<template>
  <li class="flex items-center gap-2 border-b py-2 last:border-b-0">
    <div class="flex min-w-0 flex-1 flex-col">
      <span class="truncate font-medium">{{ entry.title ?? entry.book }}</span>
      <span class="text-muted-foreground text-xs">Book · {{ entry.state }}</span>
    </div>
    <RouterLink
      :to="`/book/${entry.book}`"
      :aria-label="`Open ${entry.book}`"
      class="border-input hover:bg-accent inline-flex h-8 items-center rounded-md border px-3 text-sm"
    >Open</RouterLink>
  </li>
</template>
