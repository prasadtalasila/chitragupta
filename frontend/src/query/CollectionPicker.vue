<script setup lang="ts">
import { computed, onMounted } from "vue";

import { useExplorerStore } from "@/stores/explorer";
import { useQueryStore } from "@/stores/query";

const props = defineProps<{ chosen: string | null }>();
const emit = defineEmits<{ choose: [slug: string | null] }>();
const explorer = useExplorerStore();
const query = useQueryStore();
const listed = computed(() => explorer.collections ?? []);
// One the `.bib` no longer has still shows what the query is held to.
const missing = computed(() => {
  if (props.chosen === null || listed.value.some((entry) => entry.slug === props.chosen)) return null;
  const held = query.held?.collection;
  return held?.slug === props.chosen ? held.name : props.chosen;
});

onMounted(() => void explorer.loadCollections());
</script>

<template>
  <select
    v-if="listed.length || missing !== null"
    aria-label="Collection"
    class="border-input bg-background h-9 max-w-56 min-w-0 truncate rounded-md border px-2 text-sm"
    :value="chosen ?? ''"
    @change="emit('choose', ($event.target as HTMLSelectElement).value || null)"
  >
    <option value="">All collections</option>
    <option v-for="entry in listed" :key="entry.slug" :value="entry.slug">{{ entry.display }} ({{ entry.papers }})</option>
    <option v-if="missing !== null" :value="chosen">{{ missing }}</option>
  </select>
</template>
