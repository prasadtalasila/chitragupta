<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { hueOf, tintOf, toggleAuthor } from "@/document/tint";

const props = defineProps<{ draft: string }>();
const state = computed(() => tintOf(props.draft));
</script>

<template>
  <div data-authors role="group" aria-label="Highlight text by author" class="flex flex-wrap gap-2">
    <Button
      v-for="author in state.authors"
      :key="author"
      :data-author="author"
      size="sm"
      variant="outline"
      :aria-pressed="state.shown.includes(author)"
      :title="author === 'person' ? 'Recorded when no name was set' : undefined"
      @click="toggleAuthor(draft, author)"
    ><span data-swatch aria-hidden="true" class="author-swatch" :data-hue="hueOf(state, author) || undefined" />{{ author }}</Button>
  </div>
</template>
