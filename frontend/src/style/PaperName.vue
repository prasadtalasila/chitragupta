<script setup lang="ts">
import { computed } from "vue";

import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

const props = defineProps<{ citekey: string }>();
const titles = useLedgerTitlesStore();
const title = computed(() => titles.titles[props.citekey]);
void titles.load();
</script>

<template>
  <span class="break-words"><template v-if="title">{{ `${title} ` }}</template><span class="inline-block max-w-full wrap-anywhere" :class="title && 'text-muted-foreground text-xs'">{{ citekey }}</span></span>
</template>
