<script setup lang="ts">
import { computed, inject } from "vue";

import EditorButton from "@/cards/EditorButton.vue";
import { Button } from "@/components/ui/button";

import { type SourceRow, SOURCES } from "./context";
import { CHECK, entailment, FLAGGED, passageSays, quoted, supportSays } from "./labels";

const props = defineProps<{ row: SourceRow }>();
const sources = inject(SOURCES)!;
const card = computed(() => props.row.card);
// Read only beside a support note, which a scored support has.
const other = computed(() => card.value.support!.passage);
</script>

<template>
  <div v-if="row.state === 'edited'" class="flex flex-col gap-1.5">
    <p class="text-muted-foreground">{{ sources.says(card) }}</p>
    <Button size="xs" variant="outline" class="self-start" disabled>See source</Button>
  </div>
  <div v-else-if="row.state === 'unchecked'" class="flex flex-col gap-1.5">
    <p data-unchecked class="text-muted-foreground">{{ sources.checking ? "Checking sources…" : "Not checked yet: no passage until provenance runs." }}</p>
    <Button size="xs" class="self-start" @click="sources.seeSource(card)">See source</Button>
  </div>
  <div v-else class="flex flex-col gap-1.5">
    <p v-if="passageSays(card)" data-passage-says>{{ passageSays(card) }}</p>
    <blockquote v-else data-passage class="border-primary/50 border-s-2 ps-2 italic">{{ quoted(card.passage!) }}</blockquote>
    <div class="flex flex-wrap gap-1">
      <span class="bg-muted rounded px-1">wording: {{ card.band }}</span>
      <span data-entailment class="bg-muted rounded px-1">{{ entailment(card.support) }}</span>
    </div>
    <p v-if="supportSays(card.support)" data-support-says class="bg-muted/60 rounded px-1.5 py-1">
      {{ supportSays(card.support) }}
      <button v-if="other?.digest" type="button" class="underline underline-offset-2" @click="sources.seeSource(card, true)">Open p. {{ other.page }}</button>
    </p>
    <p v-if="row.state === 'check'" data-check class="bg-rejected text-rejected-foreground rounded px-1.5 py-1">{{ CHECK }}</p>
    <div class="flex flex-wrap gap-1.5">
      <Button size="xs" @click="sources.seeSource(card)">See source</Button>
      <template v-if="FLAGGED.includes(row.state)">
        <Button size="xs" variant="outline" :disabled="sources.busy" @click="sources.accept(card)">Accept</Button>
        <EditorButton size="xs" @press="sources.rephrase(card)">Rephrase</EditorButton>
      </template>
      <Button v-if="row.state === 'accepted'" size="xs" variant="outline" :disabled="sources.busy" @click="sources.unaccept(card.accepted_ids)">Un-accept</Button>
    </div>
  </div>
</template>
