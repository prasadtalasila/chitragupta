<script setup lang="ts">
import { onMounted } from "vue";

import { useDraftTitlesStore } from "@/stores/draftTitles";

defineProps<{ draft: string }>();
const titles = useDraftTitlesStore();

onMounted(() => void titles.load());
</script>

<template>
  <span :title="draft">{{ titles.titleOf(draft) }}</span>
</template>
