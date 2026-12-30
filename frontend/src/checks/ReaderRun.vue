<script setup lang="ts">
import { computed } from "vue";

import type { ReaderState } from "@/api/generated/review/reader";
import { newestFirst } from "@/cards/reader/reads";
import ReadAs from "@/cards/reader/ReadAs.vue";
import { SAVE_FIRST, unsaved } from "@/carry/labels";
import { changes } from "@/editor/buffers";

// An agent does the reading, so Run opens Read as…, the form beside the draft.
const props = defineProps<{ draft: string; states: readonly ReaderState[] }>();
const dirty = computed(() => (void changes.value, unsaved(props.draft)));
const last = computed(() => [...props.states].sort(newestFirst).map((one) => one.card));
</script>

<template>
  <ReadAs :draft="draft" :dirty="dirty" said="check-unsaved" :last="last" label="Run…" />
  <span v-if="dirty" id="check-unsaved" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</span>
</template>
