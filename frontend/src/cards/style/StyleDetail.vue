<script setup lang="ts">
import { computed, inject } from "vue";

import type { Dismissal } from "@/api/generated/draft/style";
import { Button } from "@/components/ui/button";

import { STYLE, type StyleRow } from "./context";

const props = defineProps<{ row: StyleRow }>();
const style = inject(STYLE)!;
const card = computed(() => props.row.finding);
const fitting = computed(() => style.fitting(card.value));
const dismissalSays = (when: Dismissal) => `dismissed ${when.date}${when.reason ? `: ${when.reason}` : ""}`;
</script>

<template>
  <p class="mb-1.5">{{ card.message }}</p>
  <p v-if="style.fixed.has(card.id)" class="text-muted-foreground">fixed, save to re-check</p>
  <template v-else-if="style.dismissalOf(card)">
    <p class="text-muted-foreground mb-1.5">{{ dismissalSays(style.dismissalOf(card)!) }}</p>
    <Button size="xs" variant="outline" :disabled="style.busy" @click="style.restore(card)">Restore</Button>
  </template>
  <template v-else-if="style.dismissing === card.id">
    <input v-model="style.reason" aria-label="Reason, optional" placeholder="Reason, optional" class="mb-1.5 w-full rounded-md border px-1.5 py-0.5" />
    <div class="flex flex-wrap items-center gap-1.5">
      <Button size="xs" :disabled="style.busy" @click="style.dismiss(card)">Dismiss</Button>
      <Button size="xs" variant="outline" @click="style.dismissing = null">Cancel</Button>
      <span class="text-muted-foreground">kept in dossier; returns if this sentence changes</span>
    </div>
  </template>
  <div v-else class="flex flex-wrap gap-1.5">
    <Button v-for="choice in card.choices" :key="choice.label" size="xs" :disabled="!fitting.includes(choice)" @click="style.fix(card, choice)">
      {{ choice.label }}
    </Button>
    <Button v-if="!fitting.length" size="xs" :variant="card.choices ? 'outline' : 'default'" @click="style.select(card)">Edit here</Button>
    <Button size="xs" variant="outline" @click="style.startDismiss(card)">Dismiss here</Button>
  </div>
  <p v-if="style.problem?.id === card.id" role="alert" class="text-destructive mt-1">{{ style.problem.text }}</p>
</template>
