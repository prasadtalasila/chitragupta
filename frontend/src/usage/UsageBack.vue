<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { buttonVariants } from "@/components/ui/button";

import { backTo } from "./ask";

const route = useRoute();
const usage = computed(() => (typeof route.query.usage === "string" ? route.query.usage : null));
</script>

<template>
  <RouterLink v-if="usage !== null" data-usage-back :to="backTo(usage)" :class="buttonVariants({ variant: 'outline', size: 'sm' })" class="shrink-0"><span aria-hidden="true">←</span> Usage results</RouterLink>
</template>
