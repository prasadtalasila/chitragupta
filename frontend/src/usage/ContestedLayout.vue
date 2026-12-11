<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { ContestedRow, DossierDiscoverPayload } from "@/api/generated/draft/dossier/discover";

import DraftName from "./DraftName.vue";
import LedgerWarning from "./LedgerWarning.vue";
import { dossierLink, draftLink, draftOpen } from "./links";
import { cited, GO } from "./parts";
import UsagePill from "./UsagePill.vue";

const props = defineProps<{ answer: DossierDiscoverPayload; usage: string }>();
const rows = computed(() => props.answer.rows as ContestedRow[]);
</script>

<template>
  <div class="flex flex-col gap-4" data-layout="contested">
    <article v-for="row in rows" :key="row.citekey" data-usage-contested class="border-border flex flex-col gap-3 rounded-lg border p-4">
      <header class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 class="font-semibold break-words">{{ row.title ?? row.citekey }}</h2>
        <span v-if="row.title" class="text-muted-foreground font-mono text-xs">{{ row.citekey }}</span>
        <span class="text-muted-foreground text-xs">{{ row.across_drafts ? "Contested across drafts" : `Contested within one draft: ${row.drafts.join(", ")}` }}</span>
      </header>
      <LedgerWarning :in-ledger="row.in_ledger" />
      <div class="grid gap-4 sm:grid-cols-2">
        <div data-side="kept" class="flex min-w-0 flex-col gap-3">
          <div v-for="(entry, at) in row.kept" :key="at" class="flex flex-col gap-1.5">
            <div class="flex flex-wrap items-center gap-2">
              <UsagePill verdict="kept" />
              <DraftName :draft="entry.draft" :path="entry.path" :to="draftOpen(entry.draft, usage, row.citekey)" />
            </div>
            <p class="text-sm break-words"><em>Why kept:</em> {{ entry.relevance }}</p>
            <p class="text-muted-foreground text-sm break-words">{{ entry.claim }}</p>
            <div class="flex flex-wrap gap-1.5">
              <template v-if="entry.path">
                <RouterLink v-for="(citation, index) in entry.citations" :key="index" :to="draftLink(entry.draft, citation.line, row.citekey, usage)" :class="GO">{{ cited(citation) }}</RouterLink>
              </template>
              <RouterLink :to="dossierLink(entry.draft, 'evidence.md', row.citekey, usage, entry.line)" :class="GO">Evidence block</RouterLink>
            </div>
          </div>
        </div>
        <div data-side="rejected" class="flex min-w-0 flex-col gap-3">
          <div v-for="(entry, at) in row.rejected" :key="at" class="flex flex-col gap-1.5">
            <div class="flex flex-wrap items-center gap-2">
              <UsagePill verdict="rejected" />
              <DraftName :draft="entry.draft" :path="entry.path" :to="draftOpen(entry.draft, usage, row.citekey)" />
            </div>
            <p class="text-sm break-words"><em>For the search:</em> <span class="font-mono">{{ entry.query }}</span></p>
            <p class="text-muted-foreground text-sm break-words">{{ entry.reason }}</p>
            <div class="flex flex-wrap gap-1.5">
              <RouterLink :to="dossierLink(entry.draft, 'rejected.md', row.citekey, usage, entry.line)" :class="GO">Rejected row</RouterLink>
              <RouterLink :to="dossierLink(entry.draft, 'retrieval.md', row.citekey, usage)" :class="GO">Retrieval log</RouterLink>
            </div>
          </div>
        </div>
      </div>
    </article>
  </div>
</template>
