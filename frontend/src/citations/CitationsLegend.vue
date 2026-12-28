<script setup lang="ts">
import { computed } from "vue";

import type { CitationsNetwork, Paper } from "@/api/generated/corpus/citations";

import { colourOf, countOf, estimateOf, RETRACTED } from "./elements";
import { MARKS, valueOf } from "./values";

const props = defineProps<{ network: CitationsNetwork }>();
const CHOSEN = ["text-chosen-1", "text-chosen-2", "text-chosen-3", "text-chosen-4", "text-chosen-5", "text-chosen-6"];
const around = computed(() => props.network.around!);
const chosen = computed(() => around.value.chosen.map((id, index) => ({ id, name: props.network.papers.find((paper) => paper.id === id)!.name, colour: CHOSEN[colourOf(index) - 1]! })));
const any = (test: (paper: Paper) => boolean) => props.network.papers.some(test);
const others = computed(() => props.network.papers.filter((paper) => !around.value.chosen.includes(paper.id)));
</script>

<template>
  <ul aria-label="Legend" class="text-muted-foreground flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 pt-2 text-xs">
    <li v-for="each in chosen" :key="each.id" class="flex items-center gap-1"><span :class="['size-2.5 rounded-full bg-current', each.colour]" aria-hidden="true" /><span :class="each.colour" aria-hidden="true">⟶</span><span>{{ each.name }} and its links</span></li>
    <li v-if="others.some((paper) => paper.kind === 'corpus')" class="flex items-center gap-1"><span :class="['size-2', MARKS.corpus]" aria-hidden="true" /><span>in corpus</span></li>
    <li v-if="others.some((paper) => paper.kind === 'external')" class="flex items-center gap-1"><span :class="['size-2', MARKS.external]" aria-hidden="true" /><span>outside</span></li>
    <li v-if="any((paper) => estimateOf(network, paper.id) !== null)" class="flex items-center gap-1"><span class="bg-estimated border-foreground size-2.5 rounded-full border border-dashed" aria-hidden="true" /><span>year estimated</span></li>
    <li v-if="any((paper) => countOf(paper) === null)" class="flex items-center gap-1"><span class="border-foreground size-2.5 rounded-full border border-dashed" aria-hidden="true" /><span>citations unknown</span></li>
    <li v-if="any((paper) => valueOf(paper, RETRACTED) === true)" class="flex items-center gap-1"><span aria-hidden="true">✕</span><span>retracted</span></li>
    <li v-if="network.edges.length" class="flex items-center gap-1"><span aria-hidden="true">→</span><span>from the cited paper to the paper citing it</span></li>
  </ul>
</template>
