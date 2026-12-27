<script setup lang="ts">
import { computed } from "vue";

import type { CitationsPaper } from "@/api/generated/corpus/citations";
import { useCitationsStore } from "@/stores/citations";

import { MARKS } from "./values";

const props = defineProps<{ view: CitationsPaper }>();
const citations = useCitationsStore();
const neighbours = computed(() =>
  [
    { id: "cites", title: "Cites", papers: props.view.cites },
    { id: "cited-by", title: "Cited by", papers: props.view.cited_by },
  ].map((group) => ({ ...group, inside: group.papers.filter((one) => one.kind === "corpus").length })),
);
</script>

<template>
  <div id="citation-links" class="flex flex-col gap-3">
    <section v-for="group in neighbours" :key="group.id" :aria-labelledby="`citation-${group.id}`">
      <h4 :id="`citation-${group.id}`" class="text-xs font-semibold">
        {{ group.title }} · {{ group.papers.length }}<span v-if="group.papers.length" class="text-muted-foreground font-normal"> ({{ group.inside }} in corpus)</span>
      </h4>
      <p v-if="!group.papers.length" class="text-muted-foreground mt-1 text-xs">None in this network.</p>
      <ul v-else class="mt-1 flex flex-col gap-1 text-xs">
        <li v-for="one in group.papers" :key="one.id">
          <button type="button" class="flex items-center gap-2 py-0.5 text-start underline-offset-4 hover:underline" @click="citations.select(one.id)">
            <span :class="['size-2 shrink-0', MARKS[one.kind]]" aria-hidden="true" />{{ one.name }}
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>
