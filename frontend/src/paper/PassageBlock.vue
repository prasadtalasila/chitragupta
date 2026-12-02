<script setup lang="ts">
import type { PaperPassage } from "@/api/generated/api/paper";

import { lineOf } from "./labels";
import PassageText from "./PassageText.vue";
import UnavailableButton from "./UnavailableButton.vue";

defineProps<{ passage: PaperPassage; name: string; whole: boolean; selected: boolean }>();
</script>

<template>
  <article
    data-passage
    :aria-label="name"
    :aria-current="selected || undefined"
    class="border-b border-l-4 px-2 py-3"
    :class="selected ? 'border-l-primary' : 'border-l-transparent'"
  >
    <p class="text-muted-foreground mb-1 text-xs">
      {{ lineOf(passage) }}<template v-if="whole"> · Whole page; not quotable</template>
    </p>
    <PassageText :text="passage.text" />
    <div v-if="selected" class="mt-2 flex gap-2">
      <UnavailableButton why="Not yet available in the webapp">Pick</UnavailableButton>
    </div>
  </article>
</template>
