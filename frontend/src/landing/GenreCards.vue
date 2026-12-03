<script setup lang="ts">
import UnavailableButton from "@/shell/UnavailableButton.vue";

import { type Genre, GENRES } from "./genres";

const emit = defineEmits<{ choose: [genre: Genre] }>();
</script>

<template>
  <section aria-labelledby="genre-cards-title" class="flex flex-col gap-2">
    <h3 id="genre-cards-title" class="text-sm font-semibold">Start a draft</h3>
    <ul class="grid gap-2 @[480px]:grid-cols-2">
      <li v-for="genre in GENRES" :key="genre.id">
        <button
          type="button"
          :data-genre="genre.id"
          class="hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-start gap-1 rounded-md border p-3 text-start focus-visible:ring-2 focus-visible:outline-none"
          @click="emit('choose', genre)"
        >
          <span class="font-medium">{{ genre.label }}</span>
          <span class="text-muted-foreground text-xs">{{ genre.hint }}</span>
        </button>
      </li>
      <li>
        <UnavailableButton data-genre="book" class="h-full w-full justify-start border-dashed p-3">Book</UnavailableButton>
      </li>
    </ul>
  </section>
</template>
