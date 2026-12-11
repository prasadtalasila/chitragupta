<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { DossierDiscoverPayload, DraftRow } from "@/api/generated/draft/dossier/discover";

import LedgerWarning from "./LedgerWarning.vue";
import { dossierLink, draftLink, draftOpen, draftScreen } from "./links";
import { cited, dossierFile, dossierLabel, fileOf, GO, runsOf } from "./parts";
import UsageJudgement from "./UsageJudgement.vue";
import UsagePill from "./UsagePill.vue";

const props = defineProps<{ answer: DossierDiscoverPayload; usage: string }>();
const runs = computed(() => runsOf(props.answer.rows as DraftRow[]));
</script>

<template>
  <div class="flex flex-col gap-8" data-layout="draft">
    <section v-for="run in runs" :key="run.draft" data-usage-draft class="flex min-w-0 flex-col gap-3">
      <header class="flex flex-wrap items-center gap-2">
        <h2 class="text-lg font-semibold break-words">{{ run.draft }}</h2>
        <span v-if="run.path" class="text-muted-foreground text-xs">{{ fileOf(run.path) }}</span>
        <RouterLink v-if="run.path" :to="draftOpen(run.draft, usage)" :class="GO">Open draft</RouterLink>
        <RouterLink :to="draftScreen(run.draft, 'dossier', usage)" :class="GO">Dossier</RouterLink>
        <RouterLink :to="draftScreen(run.draft, 'reviews', usage)" :class="GO">Reviews</RouterLink>
      </header>
      <div class="border-border overflow-x-auto rounded-lg border">
        <table class="w-full text-sm">
          <caption class="sr-only">Papers {{ run.draft }} kept or rejected</caption>
          <thead>
            <tr class="text-muted-foreground border-b text-left text-xs">
              <th scope="col" class="p-3 font-semibold">Paper</th>
              <th scope="col" class="p-3 font-semibold">Verdict</th>
              <th scope="col" class="p-3 font-semibold">Cited in</th>
              <th scope="col" class="p-3 font-semibold">Dossier</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in run.rows" :key="row.citekey" class="border-b align-top last:border-b-0">
              <td class="p-3">
                <div v-if="row.title" class="break-words">{{ row.title }}</div>
                <div class="text-muted-foreground font-mono text-xs break-all">{{ row.citekey }}</div>
                <LedgerWarning :in-ledger="row.in_ledger" />
              </td>
              <td class="p-3">
                <div class="flex flex-wrap gap-1">
                  <UsagePill v-for="verdict in row.verdicts" :key="verdict" :verdict="verdict" />
                </div>
              </td>
              <td class="p-3">
                <div v-if="run.path" data-cited class="flex flex-wrap gap-1.5">
                  <RouterLink v-for="(citation, at) in row.citations" :key="at" :to="draftLink(run.draft, citation.line, row.citekey, usage)" :class="GO">{{ cited(citation) }}</RouterLink>
                </div>
                <template v-for="(judgement, at) in row.judgements" :key="at">
                  <UsageJudgement v-if="judgement.verdict === 'rejected'" :judgement="judgement" class="mt-2" />
                </template>
              </td>
              <td class="p-3">
                <div data-dossier class="flex flex-wrap gap-1.5">
                  <RouterLink v-for="(judgement, at) in row.judgements" :key="at" :to="dossierLink(run.draft, dossierFile(judgement.file), row.citekey, usage, judgement.line)" :class="GO">{{ dossierLabel(judgement.file) }}</RouterLink>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
