<script setup lang="ts">
import DiscardButton from "@/editor/DiscardButton.vue";

import { OUTLINE_MD } from "./folds";
import { type Outline, UNSAVED } from "./useOutline";

defineProps<{ outline: Outline }>();
</script>

<template>
  <div v-if="outline.dirty.value" data-outline-unsaved class="flex flex-wrap items-center gap-2 text-xs">
    <span>{{ UNSAVED }}.</span>
    <DiscardButton :what="OUTLINE_MD" @discard="outline.discard()">Discard outline changes</DiscardButton>
  </div>
</template>
