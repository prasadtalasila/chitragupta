<script setup lang="ts">
import { useConnectionStore } from "@/stores/connection";

import PaneSection from "./PaneSection.vue";

const connection = useConnectionStore();
</script>

<template>
  <PaneSection pane="agent" title="Agent">
    <p v-if="connection.problem" role="alert">{{ connection.problem }}</p>
    <p v-else class="text-muted-foreground">Not yet available in the webapp.</p>
  </PaneSection>
</template>
