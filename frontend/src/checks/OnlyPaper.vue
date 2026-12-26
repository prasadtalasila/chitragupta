<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";

defineProps<{ only: string }>();
const route = useRoute();
const router = useRouter();
</script>

<template>
  <button
    type="button"
    data-only-chip
    :aria-label="`Paper: ${only}, remove this filter`"
    class="bg-muted/50 hover:bg-accent focus-visible:ring-ring max-w-full rounded-full border px-2.5 py-0.5 text-start font-mono text-xs break-all outline-none focus-visible:ring-2"
    @click="router.replace({ query: { ...route.query, key: undefined } })"
  >
    Paper: {{ only }} <span aria-hidden="true">✕</span>
  </button>
</template>
