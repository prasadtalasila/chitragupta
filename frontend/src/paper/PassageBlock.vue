<script setup lang="ts">
import type { PaperPassage } from "@/api/generated/api/paper";
import { Button } from "@/components/ui/button";
import UnavailableButton from "@/shell/UnavailableButton.vue";

import { lineOf } from "./labels";
import PassageText from "./PassageText.vue";

defineProps<{ passage: PaperPassage; index: number; name: string; whole: boolean; selected: boolean }>();
defineEmits<{ ask: [] }>();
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
    <PassageText :text="passage.text" :index="index" />
    <div v-if="selected" class="mt-2 flex gap-2">
      <Button variant="outline" size="sm" @click="$emit('ask')">Ask agent</Button>
      <UnavailableButton>Pick</UnavailableButton>
    </div>
  </article>
</template>
