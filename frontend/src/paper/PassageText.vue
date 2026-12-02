<script setup lang="ts">
defineProps<{ text: string }>();
</script>

<!-- Text, never markup. The one place a passage's text renders, so search highlights can be added here. -->
<template>
  <p class="max-w-(--reader-measure) whitespace-pre-wrap wrap-anywhere">{{ text }}</p>
</template>
