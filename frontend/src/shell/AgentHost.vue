<script setup lang="ts">
import { onMounted, ref } from "vue";

import { agentHost } from "./agentHost";

defineProps<{ id: string }>();
const element = ref<HTMLElement | null>(null);
onMounted(() => (agentHost.value = element.value));
</script>

<template>
  <div :id="id" ref="element" class="h-full" />
</template>
