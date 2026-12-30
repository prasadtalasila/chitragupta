<script setup lang="ts">
import { RouterLink } from "vue-router";

import { PROFILE_GROUPS, PROFILE_MENU } from "./views";

const emit = defineEmits<{ chosen: [] }>();
</script>

<!-- One page so far, a card's own included, so its entry is always the current one. -->
<template>
  <nav aria-label="Profiles" class="flex flex-col gap-3 text-sm">
    <section v-for="group in PROFILE_GROUPS" :key="group.id" :aria-labelledby="`profiles-group-${group.id}`" :data-group="group.id">
      <h3 :id="`profiles-group-${group.id}`" class="text-muted-foreground mb-1 text-xs font-semibold uppercase">{{ group.label }}</h3>
      <ul class="flex flex-col gap-0.5">
        <li v-for="entry in PROFILE_MENU" :key="entry.id">
          <RouterLink
            :to="entry.path"
            :data-view-id="entry.id"
            aria-current="page"
            :aria-describedby="`profiles-hint-${entry.id}`"
            class="border-primary bg-primary text-primary-foreground flex min-h-8 flex-col justify-center rounded-md border px-2.5 py-0.5"
            @click="emit('chosen')"
          >
            <span>{{ entry.label }}</span>
            <span :id="`profiles-hint-${entry.id}`" aria-hidden="true" class="text-xs opacity-80">{{ entry.hint }}</span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </nav>
</template>
