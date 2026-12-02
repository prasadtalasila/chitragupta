<script setup lang="ts">
import { computed } from "vue";

import UnavailableButton from "./UnavailableButton.vue";

const props = withDefaults(defineProps<{ scope?: string }>(), { scope: "read" });

const DRAFT = "draft:";

const shown = computed(() =>
  props.scope.startsWith(DRAFT) ? props.scope.slice(DRAFT.length) : "No draft: reading only",
);
</script>

<template>
  <UnavailableButton class="max-w-64">
    <span class="sr-only">Draft the conversation may write: </span>
    <span class="truncate">{{ shown }}</span>
  </UnavailableButton>
</template>
