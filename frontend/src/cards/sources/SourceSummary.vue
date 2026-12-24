<script setup lang="ts">
import type { SourceRow } from "./context";
import { stateText, TONES } from "./labels";

defineProps<{ row: SourceRow }>();
</script>

<template>
  <span class="truncate font-semibold">{{ row.card.citekey }}<template v-if="row.state !== 'edited' && row.card.passage?.page"> · p. {{ row.card.passage.page }}</template></span>
  <span :class="['ms-auto shrink-0 rounded px-1 font-medium', TONES[row.state]]">{{ stateText(row.state) }}</span>
</template>
