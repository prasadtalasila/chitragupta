<script setup lang="ts">
import type { RouteLocationRaw } from "vue-router";
import { RouterLink } from "vue-router";

defineProps<{ draft: string; path?: string | null; to: RouteLocationRaw }>();
</script>

<template>
  <RouterLink v-if="path" :to="to" class="font-medium break-words underline-offset-4 hover:underline"><slot>{{ draft }}</slot></RouterLink>
  <span v-else class="font-medium break-words"><slot>{{ draft }}</slot></span>
</template>
