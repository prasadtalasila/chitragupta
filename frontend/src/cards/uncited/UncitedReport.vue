<script setup lang="ts">
import { computed, inject } from "vue";

import { UNCITED } from "./context";

const uncited = inject(UNCITED)!;
const found = computed(() => uncited.payload);
</script>

<template>
  <p v-if="found?.note" data-uncited-note>{{ found.note }}</p>
  <p v-else data-uncited-report>Re-checks after each save<span v-if="uncited.refiling || found?.refile_running" role="status"> · re-checking…</span><span v-else-if="uncited.failed" role="status"> · re-check failed</span></p>
</template>
