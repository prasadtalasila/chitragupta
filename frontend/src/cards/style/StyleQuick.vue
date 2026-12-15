<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { STYLE, type StyleRow } from "./context";

const props = defineProps<{ row: StyleRow }>();
const emit = defineEmits<{ open: [] }>();
const style = inject(STYLE)!;
const card = computed(() => props.row.finding);

function dismiss(): void {
  style.startDismiss(card.value);
  emit("open");
}

function restore(): void {
  emit("open");
  void style.restore(card.value);
}
</script>

<template>
  <span v-if="style.fixed.has(card.id)" class="text-muted-foreground">fixed, save to re-check</span>
  <Button v-else-if="style.dismissalOf(card)" size="xs" variant="outline" :disabled="style.busy" @click="restore">Restore</Button>
  <Button v-else-if="card.choices?.length === 1" size="xs" :disabled="!style.fitting(card).length" @click="style.fix(card, card.choices[0]!)">
    {{ card.choices[0]!.label }}
  </Button>
  <Button v-else size="xs" variant="outline" @click="dismiss">Dismiss</Button>
</template>
