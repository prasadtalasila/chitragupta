<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { type UncitedRow, UNCITED } from "./context";

const props = defineProps<{ row: UncitedRow }>();
const emit = defineEmits<{ open: [] }>();
const uncited = inject(UNCITED)!;

function find(): void {
  void uncited.find(props.row.card);
  emit("open");
}
</script>

<template>
  <Button v-if="row.state === 'accepted'" size="xs" variant="outline" :disabled="uncited.busy" @click="uncited.unaccept([row.card.id])">Unaccept</Button>
  <Button v-else-if="row.card.search !== null" size="xs" variant="outline" :disabled="row.edited" @click="find">Find a source</Button>
</template>
