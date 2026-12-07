<script setup lang="ts">
import DiscardButton from "@/editor/DiscardButton.vue";

import { type Outline, OUTLINE_MD, UNSAVED } from "./useOutline";

defineProps<{ outline: Outline }>();
</script>

<template>
  <div v-if="outline.dirty.value" data-outline-unsaved class="flex flex-wrap items-center gap-2 text-xs">
    <span>{{ UNSAVED }}.</span>
    <DiscardButton :what="OUTLINE_MD" @discard="outline.discard()">Discard outline changes</DiscardButton>
  </div>
</template>
