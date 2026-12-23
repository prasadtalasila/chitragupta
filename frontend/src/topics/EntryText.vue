<script setup lang="ts">
import { piecesOf } from "./entry";

defineProps<{ entry: string }>();
</script>

<template>
  <p data-entry><template v-for="(piece, at) in piecesOf(entry)" :key="at"><em v-if="piece.italic">{{ piece.text }}</em><template v-else>{{ piece.text }}</template></template></p>
</template>
