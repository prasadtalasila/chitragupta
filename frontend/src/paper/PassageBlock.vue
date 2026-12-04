<script setup lang="ts">
import { defineAsyncComponent } from "vue";

import type { PaperPassage } from "@/api/generated/api/paper";
import { Button } from "@/components/ui/button";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useShellStore } from "@/stores/shell";

import { lineOf } from "./labels";
import PassageText from "./PassageText.vue";

// Loaded on first select, to keep it out of the initial JS.
const PickPopover = defineAsyncComponent(() => import("./PickPopover.vue"));

defineProps<{ passage: PaperPassage; index: number; name: string; whole: boolean; selected: boolean; citekey: string }>();
defineEmits<{ ask: [] }>();
const shell = useShellStore();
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
    <div v-if="selected" class="mt-2 flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" @click="$emit('ask')">Ask agent</Button>
      <UnavailableButton v-if="!passage.quotable" why="A whole page is not quotable">Pick</UnavailableButton>
      <PickPopover v-else :citekey="citekey" :index="index" :text="passage.text" />
      <span v-if="shell.picked[`${citekey}#${index}`]" data-picked class="text-xs">{{ shell.picked[`${citekey}#${index}`] }}</span>
    </div>
  </article>
</template>
