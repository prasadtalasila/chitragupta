<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { parseQueryUrl, type QueryTab, toQueryUrl } from "./url";

const TABS: readonly { tab: QueryTab; label: string }[] = [
  { tab: "new", label: "New" },
  { tab: "saved", label: "Saved" },
];
const route = useRoute();
const url = computed(() => parseQueryUrl(route.query));
</script>

<template>
  <nav aria-label="Query" data-query-tabs class="flex gap-1">
    <RouterLink
      v-for="{ tab, label } in TABS"
      :key="tab"
      :to="{ path: route.path, query: toQueryUrl({ ...url, tab }) }"
      :aria-current="url.tab === tab ? 'page' : undefined"
      class="not-aria-[current=page]:hover:bg-accent aria-[current=page]:bg-primary aria-[current=page]:text-primary-foreground inline-flex h-7 items-center rounded-md px-2.5 text-xs font-medium"
    >{{ label }}</RouterLink>
  </nav>
</template>
