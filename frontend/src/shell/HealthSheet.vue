<script setup lang="ts">
import { RouterLink } from "vue-router";

import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { statusWord } from "@/corpus/labels";
import { ageOf } from "@/landing/age";
import { findingsLine } from "@/landing/findings";
import { useStatusStore } from "@/stores/status";

const open = defineModel<boolean>("open", { required: true });
const status = useStatusStore();
</script>

<template>
  <Sheet v-model:open="open">
    <SheetContent side="right" class="w-full p-4 sm:max-w-lg">
      <SheetTitle>Corpus health</SheetTitle>
      <SheetDescription>What your corpus holds and which dossiers have drifted, as the core reports them.</SheetDescription>
      <div class="min-h-0 flex-1 space-y-4 overflow-y-auto pe-2 text-sm">
        <section aria-labelledby="health-ledger">
          <h3 id="health-ledger" class="font-semibold">All papers</h3>
          <p v-if="status.summaryProblem">{{ status.summaryProblem }}</p>
          <p v-else-if="status.absent" class="whitespace-pre-line">{{ status.absent }}</p>
          <template v-else-if="status.summary">
            <p>{{ status.summary.total }} papers, last synced {{ ageOf(status.summary.last_synced) }}</p>
            <ul>
              <li v-for="(count, name) in status.summary.counts" :key="name">{{ statusWord(name) }}: {{ count }}</li>
            </ul>
            <p>Failures: {{ status.summary.failures.deterministic }} to fix, {{ status.summary.failures.transient }} retried on the next sync</p>
          </template>
          <p v-else>Checking the corpus…</p>
        </section>
        <section aria-labelledby="health-drift">
          <h3 id="health-drift" class="font-semibold">Dossiers</h3>
          <p v-if="status.driftProblem">{{ status.driftProblem }}</p>
          <p v-else-if="status.drift === null">Checking every dossier for drift…</p>
          <p v-else-if="!status.drift.length">No dossiers yet.</p>
          <div v-for="entry in status.drift ?? []" :key="entry.name" class="border-b py-2 last:border-b-0">
            <h4 class="font-medium">{{ entry.name }}<span v-if="entry.draft === null" class="font-normal"> (draft missing)</span></h4>
            <p>{{ findingsLine(entry) }}</p>
            <ul v-if="!entry.clean" class="text-muted-foreground list-disc ps-5 text-xs">
              <li v-for="(sections, key) in entry.missing" :key="`m-${key}`">Missing: {{ key }}<template v-if="sections.length"> ({{ sections.join(", ") }})</template></li>
              <li v-for="(renamed, key) in entry.renamed" :key="`r-${key}`">Renamed: {{ key }} to {{ renamed.new }}</li>
              <li v-for="name in entry.unresolved_collections" :key="`u-${name}`">Unresolved collection: {{ name }}</li>
              <li v-for="found in entry.candidates" :key="`c-${found.citekey}`">Candidate: {{ found.citekey }}<template v-if="found.title">, {{ found.title }}</template></li>
            </ul>
          </div>
        </section>
        <section aria-labelledby="health-toolchain">
          <h3 id="health-toolchain" class="font-semibold">Toolchain</h3>
          <RouterLink to="/corpus/doctor" class="underline underline-offset-4" @click="open = false">Check the toolchain</RouterLink>
        </section>
      </div>
    </SheetContent>
  </Sheet>
</template>
