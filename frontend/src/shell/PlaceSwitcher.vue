<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";

import { PLACES, placeOf, type Place } from "./places";
import type { Screen } from "./screens";

const route = useRoute();
const layout = useLayoutStore();
const landing = useLandingStore();
const open = ref(false);
const current = computed<Place>(() => placeOf(route.meta.screen as Screen | undefined));
const label = computed(() => PLACES.find((place) => place.id === current.value)!.label);
// The Activity badge: drafts with a review older than the draft, hidden while unknown or none.
const badge = computed(() => (landing.staleDrafts ? landing.staleDrafts : null));
const BADGE = "rounded-full bg-amber-500 px-1.5 text-[10px] leading-4 font-bold text-white";

// Home's Continue list reads the index itself; elsewhere the badge asks once, when the screen is known.
watch(
  () => route.meta.screen,
  (screen) => {
    if (screen && screen !== "landing" && !landing.reviewsAsked) void landing.loadReviews();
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
  <Popover v-else v-model:open="open">
    <PopoverTrigger as-child>
      <button type="button" data-places data-place-trigger :data-place="current" class="inline-flex min-h-11 shrink-0 items-center gap-1 rounded-md border px-2 text-sm font-semibold">
        {{ label }}<span class="sr-only">, choose a place</span>
        <ChevronDown aria-hidden="true" class="size-3.5" />
        <template v-if="badge">
          <span data-place-badge aria-hidden="true" :class="BADGE">{{ badge }}</span>
          <span class="sr-only">, {{ badge }} drafts with stale reviews</span>
        </template>
      </button>
    </PopoverTrigger>
    <PopoverContent align="start" class="w-48 p-1">
      <nav aria-label="Places" class="flex flex-col">
        <RouterLink
          v-for="place in PLACES"
          :key="place.id"
          :to="place.to"
          :data-place="place.id"
          :aria-current="place.id === current ? 'page' : undefined"
          :class="['hover:bg-accent flex min-h-11 items-center gap-2 rounded-sm px-2 text-sm', place.id === current && 'bg-accent font-semibold']"
          @click="open = false"
        >
          {{ place.label }}
          <span v-if="place.id === 'activity' && badge" aria-hidden="true" :class="BADGE">{{ badge }}</span>
        </RouterLink>
      </nav>
    </PopoverContent>
  </Popover>
</template>
