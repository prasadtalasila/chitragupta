<script setup lang="ts">
import { computed } from "vue";

import { getPaperRow } from "@/api/explorer";
import type { CitationsPaper } from "@/api/generated/corpus/citations";
import type { LedgerRow } from "@/api/generated/corpus/ledger";
import { Button } from "@/components/ui/button";
import DetailPane from "@/explorer/DetailPane.vue";
import PopupActions from "@/panes/PopupActions.vue";
import { usePopupPaper } from "@/panes/usePopupPaper";
import { type Section, useCitationsStore } from "@/stores/citations";
import { loaded } from "@/stores/loaded";
import PaperLink from "@/topics/PaperLink.vue";

import CitationLinks from "./CitationLinks.vue";
import { doiLink, linkOf, MARKS, openAlexLink, textsOf, valueOf } from "./values";

const SECTIONS: readonly { id: Section; name: string }[] = [{ id: "links", name: "Cites and cited by" }];

// `graph`: whether the graph is behind, for where a filter hides the paper.
const props = defineProps<{ view: CitationsPaper; graph?: boolean }>();
const citations = useCitationsStore();
const { read } = usePopupPaper();
const paper = computed(() => props.view.paper);
// Shown as All papers shows it; a paper the ledger cannot give keeps what the network says.
const row = loaded<LedgerRow | null>(() => (paper.value.in_ledger ? { key: paper.value.id, run: () => getPaperRow(paper.value.id) } : null));
const chosen = computed(() => citations.settings.around.includes(paper.value.id));
const byline = computed(() => [paper.value.authors.join(", "), paper.value.venue].filter(Boolean).join(" · "));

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

const estimate = computed(() => {
  const found = props.view.estimated_year;
  if (!found) return null;
  const known = [found.after === null ? "" : `it cites a paper from ${found.after}`, found.before === null ? "" : `${found.after === null ? "it " : ""}is first cited in ${found.before}`].filter(Boolean);
  return `About ${found.year}, estimated: ${known.join(" and ")}. ${paper.value.kind === "corpus" ? "Your bibliography" : "The network"} has no year for it.`;
});
const hidden = computed(() => {
  if (props.graph) return "This paper is not on the graph.";
  return citations.settings.around.length ? "This paper is not around your choice, or a filter hides it." : "A filter hides this paper in the table.";
});

// The graph then shows what was asked for, which the popup would cover.
function toggle(): void {
  if (chosen.value) citations.removeAround(paper.value.id);
  else citations.addAround(paper.value.id);
  citations.select(null);
}
</script>

<template>
  <section aria-labelledby="citation-paper" class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <h3 id="citation-paper" class="font-semibold break-words">{{ paper.title ?? paper.name }}</h3>
      <p v-if="byline && !row.value" data-byline class="text-muted-foreground text-xs">{{ byline }}</p>
    </div>
    <p v-if="citations.hidden" data-hidden role="status" class="bg-muted rounded-md p-3 text-xs">{{ hidden }}</p>
    <DetailPane v-if="row.value" :row="row.value">
      <template v-if="graph" #actions><Button size="sm" variant="outline" @click="toggle">{{ chosen ? "Remove from graph" : "Add to graph" }}</Button></template>
    </DetailPane>
    <PopupActions :label="paper.id" :sections="SECTIONS" :open="citations.section" prefix="citation" @change="citations.section = $event as Section | null">
      <template v-if="!row.value" #before>
        <Button v-if="paper.in_ledger" variant="outline" size="sm" @click="read(paper.id)">Open paper</Button>
        <Button v-if="graph" variant="outline" size="sm" @click="toggle">{{ chosen ? "Remove from graph" : "Add to graph" }}</Button>
      </template>
    </PopupActions>
    <CitationLinks v-if="citations.section === 'links'" :view="view" />
    <div class="flex flex-col gap-1">
      <p data-kind class="text-xs">
        <span :class="['me-1 inline-block size-2', MARKS[paper.kind]]" aria-hidden="true" />
        <template v-if="paper.kind === 'corpus'">
          In corpus · <PaperLink v-if="paper.in_ledger" :citekey="paper.id" /><span v-else class="font-mono">{{ paper.id }}</span>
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
    <p v-if="estimate" data-estimated class="text-xs">{{ estimate }}</p>
    <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
      <template v-for="row in rows" :key="row.name">
        <dt class="text-muted-foreground">{{ row.label }}</dt>
        <dd class="min-w-0 break-words"><template v-for="(item, index) in row.items" :key="index">{{ index ? ", " : "" }}<a v-if="item.href" :href="item.href" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4">{{ item.text }}</a><template v-else>{{ item.text }}</template></template></dd>
      </template>
    </dl>
  </section>
</template>
