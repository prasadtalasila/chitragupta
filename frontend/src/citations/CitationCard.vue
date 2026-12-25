<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";
import { RouterLink } from "vue-router";

import type { CitationsPaper } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { useCitationsStore } from "@/stores/citations";
import { paperLink } from "@/usage/links";

import { doiLink, linkOf, MARKS, openAlexLink, textsOf, valueOf } from "./values";

// Loaded on the first Open: the reader is no part of the Table's chunk.
const PaperOverlay = defineAsyncComponent(() => import("@/paper/PaperOverlay.vue"));
const props = defineProps<{ view: CitationsPaper }>();
const citations = useCitationsStore();
const paper = computed(() => props.view.paper);
const byline = computed(() => [paper.value.authors.join(", "), paper.value.venue].filter(Boolean).join(" · "));

const opened = ref(false);

const IN_HEADING = ["title", "authors", "venue"];
const values = computed(() =>
  props.view.fields
    .filter((field) => !IN_HEADING.includes(field.name))
    .flatMap((field) => {
      const value = valueOf(paper.value, field.name);
      return value === undefined ? [] : [{ name: field.name, label: field.label, texts: textsOf(field, value) }];
    }),
);
const textsFor = (name: string) => values.value.find((value) => value.name === name)?.texts ?? [];
const outsideId = computed(() => (paper.value.kind === "corpus" ? null : paper.value.id));
const ids = computed(() =>
  [
    { name: "openalex", label: "OpenAlex", texts: outsideId.value === null ? textsFor("openalex") : [outsideId.value], link: openAlexLink },
    { name: "doi", label: "DOI", texts: textsFor("doi"), link: doiLink },
  ]
    .map(({ name, label, texts, link }) => ({ name, label, items: texts.map((text) => ({ text, href: link(text) })).filter((item) => item.href !== null) }))
    .filter((id) => id.items.length > 0),
);
// What is not a link under the heading keeps its row, so an odd ID is never lost.
const rows = computed(() =>
  values.value
    .map(({ name, label, texts }) => {
      const above = ids.value.find((id) => id.name === name)?.items.map((item) => item.text) ?? [];
      return { name, label, items: texts.filter((text) => !above.includes(text)).map((text) => ({ text, href: linkOf(text) })) };
    })
    .filter((row) => row.items.length > 0),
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
      <div class="flex items-start gap-3">
        <h3 id="citation-paper" class="min-w-0 flex-1 font-semibold break-words">{{ paper.title ?? paper.name }}</h3>
        <Button v-if="paper.in_ledger" variant="outline" size="sm" @click="opened = true">Open</Button>
      </div>
      <p v-if="byline" data-byline class="text-muted-foreground text-xs">{{ byline }}</p>
      <p data-kind class="text-xs">
        <span :class="['me-1 inline-block size-2', MARKS[paper.kind]]" aria-hidden="true" />
        <template v-if="paper.kind === 'corpus'">
          In corpus · <RouterLink v-if="paper.in_ledger" :to="paperLink(paper.id)" class="font-mono underline underline-offset-4">{{ paper.id }}</RouterLink><span v-else class="font-mono">{{ paper.id }}</span>
        </template>
        <template v-else>Outside<template v-if="openAlexLink(paper.id) === null"> · {{ paper.id }}</template></template>
      </p>
      <p v-if="ids.length" data-ids class="flex flex-wrap gap-x-4 gap-y-1 text-xs">
        <span v-for="id in ids" :key="id.name" class="min-w-0 break-words">
          <span class="text-muted-foreground">{{ id.label }}</span>{{ " " }}<template v-for="(item, index) in id.items" :key="index">{{ index ? ", " : "" }}<a :href="item.href!" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4">{{ item.text }}</a></template>
        </span>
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
    <PaperOverlay v-if="opened" :citekey="paper.id" :passage="null" description="From your corpus." marker="" @close="opened = false" />
  </section>
</template>
