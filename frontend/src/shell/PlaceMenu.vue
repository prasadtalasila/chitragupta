<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { ref } from "vue";
import { RouterLink } from "vue-router";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import { BADGE, PLACES, type Place } from "./places";

defineProps<{ current: Place; label: string; badge: number | null }>();
const open = ref(false);
</script>

<template>
  <Popover v-model:open="open">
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
