<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { READER, type ReaderRow } from "./context";

defineProps<{ row: ReaderRow }>();
const reader = inject(READER)!;
</script>

<template>
  <Button v-if="row.state === 'open'" size="xs" variant="outline" @click="reader.fix(row.finding)">Ask agent to fix</Button>
  <Button v-else-if="reader.undoable(row)" size="xs" variant="outline" :disabled="reader.doing !== null" @click="reader.undoRow(row)">Undo</Button>
</template>
