<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { DossierDiscoverPayload, PaperRow } from "@/api/generated/draft/dossier/discover";

import DraftName from "./DraftName.vue";
import LedgerWarning from "./LedgerWarning.vue";
import { dossierLink, draftLink, draftOpen, paperLink, reviewLink } from "./links";
import { cited, dossierFile, dossierLabel, fileOf, GO } from "./parts";
import UsageJudgement from "./UsageJudgement.vue";
import UsagePill from "./UsagePill.vue";

const props = defineProps<{ answer: DossierDiscoverPayload; usage: string }>();
const rows = computed(() => props.answer.rows as PaperRow[]);
const side = computed(() => (props.answer.filters.paper ? rows.value[0] : undefined));
</script>

<template>
  <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]" data-layout="paper">
    <section class="flex min-w-0 flex-col gap-3" aria-label="Drafts that use the paper">
      <article v-for="(row, index) in rows" :key="index" data-usage-card class="border-border flex flex-col gap-2 rounded-lg border p-4">
        <div class="flex flex-wrap items-center gap-2">
          <DraftName :draft="row.draft" :path="row.path" :to="draftOpen(row.draft, usage, row.citekey)" />
          <UsagePill v-for="verdict in row.verdicts" :key="verdict" :verdict="verdict" />
          <span v-if="row.path" class="text-muted-foreground text-xs">{{ fileOf(row.path) }}</span>
          <span v-if="!side" class="text-muted-foreground font-mono text-xs">{{ row.citekey }}</span>
        </div>
        <LedgerWarning :in-ledger="row.in_ledger" />
        <UsageJudgement v-for="(judgement, at) in row.judgements" :key="at" :judgement="judgement" />
        <div class="flex flex-wrap items-center gap-2">
          <span v-if="row.path && row.citations.length" data-cited class="contents">
            <span class="text-muted-foreground text-xs">Cited in</span>
            <RouterLink v-for="(citation, at) in row.citations" :key="at" :to="draftLink(row.draft, citation.line, row.citekey, usage)" :class="GO">{{ cited(citation) }}</RouterLink>
          </span>
          <span data-dossier class="contents">
            <RouterLink v-for="(judgement, at) in row.judgements" :key="at" :to="dossierLink(row.draft, dossierFile(judgement.file), row.citekey, usage, judgement.line)" :class="GO">{{ dossierLabel(judgement.file) }}</RouterLink>
            <RouterLink :to="reviewLink(row.draft, 'support', row.citekey, usage)" :class="GO">Support review</RouterLink>
          </span>
        </div>
      </article>
    </section>
    <aside v-if="side" data-usage-paper class="flex flex-col gap-2 self-start">
      <span class="text-muted-foreground text-xs tracking-wider uppercase">Paper</span>
      <h2 class="text-lg font-semibold break-words">{{ side.title ?? side.citekey }}</h2>
      <span class="font-mono text-xs break-all">{{ side.citekey }}</span>
      <RouterLink :to="paperLink(side.citekey)" :class="GO" class="self-start">Open in reader</RouterLink>
      <span class="text-muted-foreground text-xs">Topics</span>
      <ul class="flex flex-wrap gap-1.5" aria-label="Topics">
        <li v-for="topic in side.topics" :key="topic.label" data-topic class="bg-muted rounded-full border px-2.5 py-0.5 text-xs">{{ topic.label }}</li>
      </ul>
      <p class="text-muted-foreground text-xs">Each draft name opens that draft. A line opens the draft scrolled to it.</p>
    </aside>
  </div>
</template>
