<script setup lang="ts">
import { RouterLink, useRoute } from "vue-router";

import { useProfileStore } from "@/stores/profile";

defineProps<{ card: string }>();
const route = useRoute();
const profile = useProfileStore();
void profile.load();
</script>

<template>
  <RouterLink :to="{ path: route.path, query: { step: 'scope' } }" data-draft-reader class="mt-1 flex w-fit max-w-full items-center text-sm underline-offset-2 hover:underline">
    <span class="min-w-0 wrap-anywhere">Reader: {{ profile.recorded(card) }} <span class="text-muted-foreground whitespace-nowrap">▸ Scope</span></span>
  </RouterLink>
</template>
