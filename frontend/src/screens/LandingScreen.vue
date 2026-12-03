<script setup lang="ts">
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
</script>

<template>
  <ScreenLayout screen="landing">
    <template #flex>
      <PaneSection pane="main" title="Home" lead />
    </template>
  </ScreenLayout>
</template>
