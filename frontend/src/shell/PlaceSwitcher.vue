<script setup lang="ts">
import { computed, defineAsyncComponent, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";

import { BADGE, PLACES, placeOf, type Place } from "./places";
import type { Screen } from "./screens";

const route = useRoute();
const layout = useLayoutStore();
const landing = useLandingStore();
const current = computed<Place>(() => placeOf(route.meta.screen as Screen | undefined));
const label = computed(() => PLACES.find((place) => place.id === current.value)!.label);
// The Activity badge: drafts with a review older than the draft, hidden while unknown or none.
const badge = computed(() => (landing.staleDrafts ? landing.staleDrafts : null));
// Below 1200px only, so loaded on first use, to keep the popover out of the initial JS (the 150 KB budget).
const PlaceMenu = defineAsyncComponent(() => import("./PlaceMenu.vue"));

// Home's Continue list reads the index itself; elsewhere the badge reads it again on each move to another screen.
watch(
  () => route.meta.screen,
  (screen) => {
    if (screen && screen !== "landing") void landing.loadReviews();
  },
  { immediate: true },
);
</script>

<template>
  <nav v-if="layout.tier === 'wide'" data-places aria-label="Places" class="flex shrink-0 overflow-hidden rounded-md border text-sm">
    <RouterLink
      v-for="place in PLACES"
      :key="place.id"
      :to="place.to"
      :data-place="place.id"
      :aria-current="place.id === current ? 'page' : undefined"
      :class="[
        'inline-flex items-center gap-1 border-e px-2.5 py-0.5 last:border-e-0',
        place.id === current ? 'bg-primary text-primary-foreground font-semibold' : 'hover:bg-accent',
      ]"
    >
      {{ place.label }}
      <template v-if="place.id === 'activity' && badge">
        <span data-place-badge aria-hidden="true" :class="BADGE">{{ badge }}</span>
        <span class="sr-only">, {{ badge }} drafts with stale reviews</span>
      </template>
    </RouterLink>
  </nav>
  <PlaceMenu v-else :current="current" :label="label" :badge="badge" />
</template>
