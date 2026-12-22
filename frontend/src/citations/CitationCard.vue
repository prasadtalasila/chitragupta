<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { CitationsPaper } from "@/api/generated/corpus/citations";
import { useCitationsStore } from "@/stores/citations";

import { linkOf, MARKS, textsOf, valueOf } from "./values";

const props = defineProps<{ view: CitationsPaper }>();
const citations = useCitationsStore();
const paper = computed(() => props.view.paper);
const byline = computed(() => [paper.value.authors.join(", "), paper.value.venue].filter(Boolean).join(" · "));

const IN_HEADING = ["title", "authors", "venue"];
const rows = computed(() =>
  props.view.fields
    .filter((field) => !IN_HEADING.includes(field.name))
    .flatMap((field) => {
      const value = valueOf(paper.value, field.name);
      if (value === undefined) return [];
      return [{ name: field.name, label: field.label, items: textsOf(field, value).map((text) => ({ text, href: linkOf(field.name, text) })) }];
    }),
);
const neighbours = computed(() =>
  [
    { id: "cites", title: "Cites", papers: props.view.cites },
    { id: "cited-by", title: "Cited by", papers: props.view.cited_by },
  ].map((group) => ({ ...group, inside: group.papers.filter((one) => one.kind === "corpus").length })),
);
</script>

<template>
  <section aria-labelledby="citation-paper" class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <h3 id="citation-paper" class="font-semibold">{{ paper.title ?? paper.name }}</h3>
      <p v-if="byline" data-byline class="text-muted-foreground text-xs">{{ byline }}</p>
      <p data-kind class="text-xs">
        <span :class="['me-1 inline-block size-2', MARKS[paper.kind]]" aria-hidden="true" />
        <template v-if="paper.kind === 'corpus'">
          In corpus · <RouterLink v-if="paper.in_ledger" :to="`/paper/${paper.id}`" class="font-mono underline underline-offset-4">{{ paper.id }}</RouterLink><span v-else class="font-mono">{{ paper.id }}</span>
        </template>
        <template v-else>
          Outside · OpenAlex <a v-if="/^W\d+$/.test(paper.id)" :href="`https://openalex.org/${paper.id}`" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4">{{ paper.id }}</a><template v-else>{{ paper.id }}</template>
        </template>
      </p>
    </div>
    <p v-for="(note, index) in view.advice" :key="index" data-advice class="bg-muted rounded-md p-3 text-xs break-words">{{ note }}</p>
    <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
      <template v-for="row in rows" :key="row.name">
        <dt class="text-muted-foreground">{{ row.label }}</dt>
        <dd class="min-w-0 break-words"><template v-for="(item, index) in row.items" :key="index">{{ index ? ", " : "" }}<a v-if="item.href" :href="item.href" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4">{{ item.text }}</a><template v-else>{{ item.text }}</template></template></dd>
      </template>
    </dl>
    <section v-for="group in neighbours" :key="group.id" :aria-labelledby="`citation-${group.id}`">
      <h4 :id="`citation-${group.id}`" class="text-xs font-semibold">
        {{ group.title }} · {{ group.papers.length }}<span v-if="group.papers.length" class="text-muted-foreground font-normal"> ({{ group.inside }} in corpus)</span>
      </h4>
      <p v-if="!group.papers.length" class="text-muted-foreground mt-1 text-xs">None in this network.</p>
      <ul v-else class="mt-1 flex flex-col gap-1 text-xs">
        <li v-for="one in group.papers" :key="one.id">
          <button type="button" class="flex items-center gap-2 text-start underline-offset-4 hover:underline" @click="citations.select(one.id)">
            <span :class="['size-2 shrink-0', MARKS[one.kind]]" aria-hidden="true" />{{ one.name }}
          </button>
        </li>
      </ul>
    </section>
  </section>
</template>
