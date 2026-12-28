<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import ConfirmBind from "@/steps/ConfirmBind.vue";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";
import { useStatusStore } from "@/stores/status";

import DossierRow from "./DossierRow.vue";
import DraftTree from "./DraftTree.vue";

const OFFLINE = "This cannot load while the server is not answering.";

// Drafts just written, whose groups open.
defineProps<{ reveal?: readonly string[] }>();
const landing = useLandingStore();
const layout = useLayoutStore();
const route = useRoute();
// The tree is driven by draft files: a dossier folder whose draft is not on disk is listed apart.
const orphans = computed(() => (status.drift ?? []).filter((found) => found.draft === null));
// No drift mark is not "no drift" while the check failed or could not read the corpus.
const driftNote = computed(() => {
  if (status.driftState === "error") return `Drift is unknown: ${status.driftProblem}`;
  if (status.driftState === "offline") return "Drift is unknown while the server is not answering.";
  return status.drift?.some((found) => !found.corpus_available) ? "Drift is unknown: the corpus could not be read." : null;
});
const genre = computed(() => (typeof route.query.genre === "string" ? route.query.genre : undefined));
const status = useStatusStore();
const chosen = ref({ draft: "", title: "" });
const confirming = ref(false);

// A draft opens its steps; whether the agent may write it is the person's choice in the dialog.
function confirm(draft: string, title: string): void {
  chosen.value = { draft, title };
  confirming.value = true;
}

onMounted(() => {
  void landing.load();
  void landing.loadReviews();
});
</script>

<template>
  <section aria-labelledby="continue-title" class="flex min-w-0 flex-col gap-2">
    <div class="flex flex-wrap items-center gap-2">
      <h3 id="continue-title" class="me-auto text-sm font-semibold">Continue</h3>
      <slot name="start" />
    </div>
    <slot name="told" />
    <div role="status" :aria-busy="landing.state === 'loading' || undefined">
      <p v-if="landing.state === 'loading'">Loading the drafts…</p>
      <p v-else-if="landing.state === 'error'">{{ landing.problem }}</p>
      <p v-else-if="landing.state === 'offline'">{{ OFFLINE }}</p>
      <p v-else-if="landing.state === 'ready' && !landing.drafts.length && !landing.books.length">No drafts yet. {{ layout.tier === "narrow" ? "Press New draft to start one." : "Start one from a card." }}</p>
    </div>
    <Button v-if="landing.state === 'error' || landing.state === 'offline'" variant="outline" size="sm" class="self-start" @click="landing.load()">Try again</Button>
    <DraftTree v-if="landing.drafts.length || landing.books.length" :entries="landing.drafts" :books="landing.books" label="Drafts" :open="genre" :reveal="reveal" @open="confirm" />
    <p v-if="driftNote" data-drift-note class="text-muted-foreground text-xs">{{ driftNote }}</p>
    <details v-if="orphans.length" data-folders-without-draft class="text-sm">
      <summary class="cursor-pointer underline-offset-4 hover:underline">Show folders without a draft ({{ orphans.length }})</summary>
      <ul aria-label="Folders without a draft">
        <DossierRow v-for="entry in orphans" :key="entry.name" :entry="entry" />
      </ul>
    </details>
    <ConfirmBind v-if="chosen.draft" v-model:open="confirming" :draft="chosen.draft" :title="chosen.title" />
  </section>
</template>
