<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";

const router = useRouter();
const text = ref("");

// No suggestions here: the top bar's box has them, and two lists on one screen would compete for the arrow keys.
function find(): void {
  const q = text.value.trim();
  void router.push({ name: "explorer", query: q ? { q } : {} });
}
</script>

<template>
  <form role="search" aria-label="Find a paper" class="flex" @submit.prevent="find">
    <input
      v-model="text"
      type="search"
      aria-label="Find a paper: citekey, author or title"
      placeholder="Find a paper: citekey, author or title"
      class="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
    >
  </form>
</template>
