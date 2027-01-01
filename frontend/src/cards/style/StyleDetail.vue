<script setup lang="ts">
import { computed, inject, useId } from "vue";

import { Button } from "@/components/ui/button";
import { SPELLING } from "@/editor/findings";

import { STYLE, type StyleRow } from "./context";
import { dismissalSays } from "./dismissals";
import DismissForm from "./DismissForm.vue";
import SpellingChoices from "./SpellingChoices.vue";

const props = defineProps<{ row: StyleRow; asked?: boolean }>();
const style = inject(STYLE)!;
const card = computed(() => props.row.finding);
const fitting = computed(() => style.fitting(card.value));
const waiting = useId();
</script>

<template>
  <p class="mb-1.5">{{ card.message }}</p>
  <p v-if="style.fixed.has(card.id)" class="text-muted-foreground">fixed, save to re-check</p>
  <template v-else-if="style.dismissalOf(card)">
    <p class="text-muted-foreground mb-1.5">{{ dismissalSays(style.dismissalOf(card)!) }}</p>
    <Button size="xs" variant="outline" :disabled="style.busy" @click="style.restore(card)">Restore</Button>
  </template>
  <DismissForm v-else-if="style.dismissing === card.id" v-model="style.reason" :busy="style.busy || style.waits(card)" :waits="waiting" @dismiss="style.dismiss(card)" @cancel="style.dismissing = null" />
  <div v-else class="flex flex-wrap gap-1.5">
    <SpellingChoices v-if="card.rule === SPELLING" :row="row" :asked="asked" />
    <Button v-for="choice in card.choices" :key="choice.label" size="xs" :disabled="!fitting.includes(choice)" @click="style.fix(card, choice)">
      {{ choice.label }}
    </Button>
    <Button v-if="!fitting.length" size="xs" :variant="card.choices || card.rule === SPELLING ? 'outline' : 'default'" @click="style.select(card)">Edit here</Button>
    <Button size="xs" variant="outline" :disabled="style.waits(card)" :aria-describedby="style.waits(card) ? waiting : undefined" @click="style.startDismiss(card)">Dismiss here</Button>
  </div>
  <p v-if="style.waits(card)" :id="waiting" class="text-muted-foreground mt-1">Save to dismiss it.</p>
  <p v-if="style.problem?.id === card.id" role="alert" class="text-destructive mt-1">{{ style.problem.text }}</p>
</template>
