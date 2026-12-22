<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { keyOf, VERBATIM, type VerbatimRow } from "./context";
import { pages, unquotable } from "./labels";
import MarkedRuns from "./Marked.vue";

const props = defineProps<{ row: VerbatimRow }>();
const verbatim = inject(VERBATIM)!;
const card = computed(() => props.row.card);
const quotable = computed(() => Boolean(card.value.quote) && card.value.state !== "accepted" && verbatim.quotes());
const why = computed(() => (verbatim.quotes() ? unquotable(card.value) : null));
const heading = computed(() => (card.value.kind === "copied" ? `Draft and source: the same ${card.value.matched_words} words` : `${card.value.matched_words} words match the source, in order`));
const where = computed(() => `${pages(card.value)} · ${card.value.cites_source ? "this paragraph cites the paper" : "this paragraph does not cite the paper"}`);
const also = computed(() => card.value.also.map((one) => `${one.citekey}, ${pages(one)}`).join("; "));
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <p v-if="row.edited" class="text-muted-foreground">edited, re-checks after save</p>
    <template v-else>
      <template v-if="card.source">
        <p data-block-head class="text-muted-foreground font-medium">Draft</p>
        <blockquote class="border-foreground/30 border-s-2 ps-2"><MarkedRuns :runs="card.draft" /></blockquote>
        <p data-block-head class="text-muted-foreground font-medium">Source</p>
        <blockquote class="border-primary border-s-2 ps-2"><MarkedRuns :runs="card.source" /></blockquote>
      </template>
      <template v-else>
        <p data-block-head class="text-muted-foreground font-medium">{{ heading }}</p>
        <blockquote class="border-primary border-s-2 ps-2"><MarkedRuns :runs="card.draft" /></blockquote>
      </template>
      <p data-where class="text-muted-foreground wrap-anywhere">{{ card.citekey }} · {{ where }}</p>
      <p v-if="also" data-also class="text-muted-foreground wrap-anywhere">The same words are in {{ also }}.</p>
    </template>
    <div class="flex flex-wrap items-center gap-1">
      <Button v-if="quotable" size="xs" :disabled="row.edited" @click="verbatim.quote(card)">Quote it</Button>
      <Button size="xs" :variant="quotable ? 'outline' : 'default'" :disabled="row.edited" @click="verbatim.seeing = card">See source</Button>
      <Button v-if="card.state === 'accepted'" size="xs" variant="outline" :disabled="verbatim.busy || row.edited" @click="verbatim.unaccept(card.accepted_ids)">Unaccept</Button>
      <Button v-else size="xs" variant="outline" :disabled="verbatim.busy || row.edited" @click="verbatim.accept(card)">{{ verbatim.accepting?.key === keyOf(card) ? "Accepting…" : "Accept" }}</Button>
      <Button v-if="card.state !== 'accepted' || row.edited" size="xs" variant="outline" @click="verbatim.rephrase(card)">Rephrase</Button>
    </div>
    <p v-if="why && !row.edited && card.state !== 'accepted'" data-no-quote class="text-muted-foreground">{{ why }}</p>
    <p v-if="verbatim.says(card)" role="alert" class="text-destructive">{{ verbatim.says(card) }}</p>
  </div>
</template>
