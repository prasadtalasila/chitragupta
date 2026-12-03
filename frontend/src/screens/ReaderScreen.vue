<script setup lang="ts">
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
</script>

<template>
  <ScreenLayout screen="reader" side-title="Results">
    <template #side>
      <PaneSection pane="list" title="Results" />
    </template>
    <template #flex>
      <PaneSection pane="paper" title="Paper" lead />
    </template>
  </ScreenLayout>
</template>
