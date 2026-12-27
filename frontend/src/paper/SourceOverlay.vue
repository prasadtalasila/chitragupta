<script setup lang="ts">
import { computed, ref } from "vue";

import type { SourceCard } from "@/api/generated/review/sources";
import EditorButton from "@/cards/EditorButton.vue";
import { FLAGGED, startReason, supportSays } from "@/cards/sources/labels";
import { Button } from "@/components/ui/button";

import PaperOverlay from "./PaperOverlay.vue";

// `other`: open on the passage support scored, which differs from the one provenance matched.
const props = defineProps<{ card: SourceCard; other?: boolean; busy?: boolean }>();
const emit = defineEmits<{ close: []; accept: []; rephrase: [] }>();
const scored = ref(props.other === true);
const support = computed(() => props.card.support);
const passage = computed(() => (scored.value ? support.value!.passage : props.card.passage));
// No passage or an unreadable source: nothing to find, so the whole paper from its start.
const opened = computed(() => (props.card.note === null ? (passage.value ?? null) : null));
const reason = computed(() => (scored.value ? null : startReason(props.card)));
const score = (value: number | null) => value!.toFixed(2);
const header = computed(() => {
  const page = `p. ${passage.value?.page}`;
  if (scored.value) return `${page} · the passage support scored · entailment ${score(support.value!.score)}`;
  const parts = [page, passage.value?.digest === null ? "matched page" : "matched passage"];
  if (props.card.band) parts.push(`wording: ${props.card.band}`);
  if (support.value?.same_passage && !support.value.stale) parts.push(`entailment ${score(support.value.score)}`);
  return parts.join(" · ");
});
const note = computed(() => (scored.value || !support.value || support.value.same_passage ? null : supportSays(support.value)));
const flagged = computed(() => FLAGGED.includes(props.card.state));
</script>

<template>
  <PaperOverlay :citekey="card.citekey" :passage="opened" :description="`Cited at line ${card.line}: “${card.claim}”`" :marker="header" :reason="reason ?? undefined" @close="emit('close')">
    <template #note>
      <p v-if="note" data-support-says class="bg-muted/60 rounded px-1.5 py-1 text-sm">
        {{ note }}
        <button v-if="support!.passage?.digest" type="button" class="underline underline-offset-2" @click="scored = true">Open p. {{ support!.passage.page }}</button>
      </p>
    </template>
    <template v-if="flagged" #footer>
      <div class="flex items-center justify-end gap-1.5">
        <Button size="sm" variant="outline" :disabled="busy" @click="emit('accept')">Accept</Button>
        <EditorButton size="sm" over @press="emit('rephrase')">Rephrase</EditorButton>
      </div>
    </template>
  </PaperOverlay>
</template>
