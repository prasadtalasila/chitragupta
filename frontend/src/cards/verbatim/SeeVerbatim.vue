<script setup lang="ts">
import { computed, defineAsyncComponent, inject } from "vue";

import type { VerbatimCard } from "@/api/generated/review/verbatim-cards";
import EditorButton from "@/cards/EditorButton.vue";
import { Button } from "@/components/ui/button";

import { keyOf, VERBATIM } from "./context";
import { badge, pages } from "./labels";

// Loaded on the first See source, like the Source cards' overlay, so the draft workspace's own chunk stays small.
const PaperOverlay = defineAsyncComponent(() => import("@/paper/PaperOverlay.vue"));
const verbatim = inject(VERBATIM)!;
const card = computed(() => verbatim.seeing);
const words = computed(() => card.value!.draft.map((run) => run.text).join(""));

function then(act: (card: VerbatimCard) => unknown): void {
  const seen = card.value!;
  verbatim.seeing = null;
  act(seen);
}
</script>

<template>
  <PaperOverlay
    v-if="card"
    :key="keyOf(card)"
    :citekey="card.citekey"
    :passage="card.passage"
    :description="`Line ${card.line}: “${words}”`"
    :marker="`${pages({ page: card.passage?.page ?? card.page, end_page: card.passage?.page ?? card.end_page })} · ${badge(card).text}`"
    @close="verbatim.seeing = null"
  >
    <template v-if="card.state !== 'accepted'" #footer>
      <div class="flex items-center justify-end gap-1.5">
        <Button size="sm" variant="outline" :disabled="verbatim.busy" @click="then(verbatim.accept)">Accept</Button>
        <EditorButton size="sm" over @press="then(verbatim.rephrase)">Rephrase</EditorButton>
      </div>
    </template>
  </PaperOverlay>
</template>
