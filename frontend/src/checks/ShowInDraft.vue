<script setup lang="ts">
import { RouterLink, useRoute } from "vue-router";

import { Button } from "@/components/ui/button";

defineProps<{ line: number }>();
const route = useRoute();

// Read view, which shows the file the report was made from: an editor's lines may have moved.
function to(line: number) {
  return { path: route.path, query: { ...route.query, step: "content", line: String(line), key: undefined, mode: undefined, pane: undefined } };
}
</script>

<template>
  <Button as-child size="sm" variant="outline"><RouterLink :to="to(line)" :aria-label="`Show in draft, line ${line}`">Show in draft</RouterLink></Button>
</template>
