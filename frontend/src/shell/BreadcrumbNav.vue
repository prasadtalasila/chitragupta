<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

export interface Crumb {
  label: string;
  to?: RouteLocationRaw;
}

const props = defineProps<{ trail?: readonly Crumb[] }>();
const route = useRoute();

const SCREEN_CRUMBS: Readonly<Record<string, readonly Crumb[]>> = {
  landing: [{ label: "Home" }],
  explorer: [{ label: "Corpus" }],
};

const crumbs = computed(() => props.trail ?? SCREEN_CRUMBS[String(route.name)] ?? []);
</script>

<template>
  <nav v-if="crumbs.length" aria-label="Breadcrumb" class="min-w-0 text-sm">
    <ol class="flex min-w-0 items-center gap-1">
      <li v-for="(crumb, index) in crumbs" :key="index" class="flex min-w-0 items-center gap-1">
        <span v-if="index" aria-hidden="true" class="text-muted-foreground">▸</span>
        <RouterLink v-if="crumb.to && index < crumbs.length - 1" :to="crumb.to" class="truncate underline-offset-2 hover:underline">{{ crumb.label }}</RouterLink>
        <span v-else class="truncate" :aria-current="index === crumbs.length - 1 ? 'page' : undefined">{{ crumb.label }}</span>
      </li>
    </ol>
  </nav>
</template>
