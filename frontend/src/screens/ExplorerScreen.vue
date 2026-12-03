<script setup lang="ts">
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
</script>

<template>
  <ScreenLayout screen="explorer" side-title="Details">
    <template #flex>
      <PaneSection pane="table" title="Corpus" lead />
    </template>
    <template #side>
      <PaneSection pane="detail" title="Details" />
    </template>
  </ScreenLayout>
</template>
