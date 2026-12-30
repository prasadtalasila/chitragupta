<script setup lang="ts">
import { computed, inject } from "vue";

import EditorButton from "@/cards/EditorButton.vue";
import FindSource from "@/cards/FindSource.vue";
import { Button } from "@/components/ui/button";

import { keyOf, type UncitedRow, UNCITED } from "./context";

const props = defineProps<{ row: UncitedRow }>();
const uncited = inject(UNCITED)!;
const card = computed(() => props.row.card);
const where = computed(() => {
  const section = card.value.section === null ? "Before the first heading" : `§ ${card.value.section}`;
  return `${section} · ${card.value.block_cites ? "the paragraph cites elsewhere" : "no citation in this paragraph"}`;
});
</script>

<template>
  <div v-if="row.edited" class="flex flex-col gap-1.5">
    <p class="text-muted-foreground">edited, re-checks after save · Find a source and Accept wait until then</p>
    <div class="flex flex-wrap gap-1.5">
      <Button size="xs" disabled>Find a source</Button>
      <Button size="xs" variant="outline" disabled>Accept</Button>
      <EditorButton size="xs" @press="uncited.editHere(card)">Edit here</EditorButton>
    </div>
  </div>
  <div v-else class="flex flex-col gap-1.5">
    <blockquote data-sentence class="border-uncited-foreground/50 border-s-2 ps-2 italic">“{{ card.sentence }}”</blockquote>
    <p data-where class="text-muted-foreground">{{ where }}</p>
    <div class="flex flex-wrap gap-1.5">
      <template v-if="row.state !== 'accepted'">
        <Button v-if="card.search !== null" size="xs" @click="uncited.find(card)">Find a source</Button>
        <span v-else data-too-long class="text-muted-foreground self-center">This sentence is too long to search</span>
        <Button v-if="uncited.failed && !uncited.ready" size="xs" variant="outline" @click="uncited.retry()">Retry</Button>
        <Button v-else size="xs" variant="outline" :disabled="uncited.busy || !uncited.ready" @click="uncited.accept(card)">{{ uncited.ready ? "Accept" : "re-checking…" }}</Button>
      </template>
      <Button v-else size="xs" variant="outline" :disabled="uncited.busy" @click="uncited.unaccept([card.id])">Unaccept</Button>
      <EditorButton size="xs" @press="uncited.editHere(card)">Edit here</EditorButton>
    </div>
    <FindSource v-if="row.state !== 'accepted'" :finder="uncited.finder" :of="keyOf(card)" />
  </div>
</template>
