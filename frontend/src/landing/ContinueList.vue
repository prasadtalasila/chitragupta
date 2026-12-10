<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import ConfirmBind from "@/steps/ConfirmBind.vue";
import { useLandingStore } from "@/stores/landing";
import { useStatusStore } from "@/stores/status";

import DossierRow from "./DossierRow.vue";
import DraftTree from "./DraftTree.vue";

const UNAVAILABLE = "Not yet available in the webapp.";
const OFFLINE = "This cannot load while the server is not answering.";

const landing = useLandingStore();
const route = useRoute();
const genre = computed(() => (typeof route.query.genre === "string" ? route.query.genre : undefined));
const status = useStatusStore();
const chosen = ref({ draft: "", title: "" });
const confirming = ref(false);

// A draft opens its steps; whether the agent may write it is the person's choice in the dialog.
function confirm(draft: string, title: string): void {
  chosen.value = { draft, title };
  confirming.value = true;
}

onMounted(() => void landing.load());
</script>

<template>
  <section aria-labelledby="continue-title" class="flex min-w-0 flex-col gap-2">
    <h3 id="continue-title" class="text-sm font-semibold">Continue</h3>
    <Tabs default-value="drafts" class="gap-2">
      <TabsList aria-label="Continue">
        <TabsTrigger value="drafts">Drafts</TabsTrigger>
        <TabsTrigger value="dossiers">Dossiers</TabsTrigger>
        <TabsTrigger value="reviews">Reviews</TabsTrigger>
      </TabsList>
      <TabsContent value="drafts">
        <div role="status" :aria-busy="landing.state === 'loading' || undefined">
          <p v-if="landing.state === 'loading'">Loading the drafts…</p>
          <p v-else-if="landing.state === 'error'">{{ landing.problem }}</p>
          <p v-else-if="landing.state === 'offline'">{{ OFFLINE }}</p>
          <p v-else-if="landing.state === 'ready' && !landing.drafts.length && !landing.books.length">No drafts yet. Start one from a card.</p>
        </div>
        <Button v-if="landing.state === 'error' || landing.state === 'offline'" variant="outline" size="sm" class="mt-2" @click="landing.load()">Try again</Button>
        <DraftTree v-if="landing.drafts.length || landing.books.length" :entries="landing.drafts" :books="landing.books" label="Drafts" :open="genre" @open="confirm" />
      </TabsContent>
      <TabsContent value="dossiers">
        <div role="status" :aria-busy="status.driftState === 'loading' || undefined">
          <p v-if="status.driftState === 'loading' || status.driftState === 'idle'">Checking every dossier for drift…</p>
          <p v-else-if="status.driftState === 'error'">{{ status.driftProblem }}</p>
          <p v-else-if="status.driftState === 'offline'">{{ OFFLINE }}</p>
          <p v-else-if="!status.drift?.length">No dossiers yet. Start one from a card.</p>
        </div>
        <Button v-if="status.driftState === 'error' || status.driftState === 'offline'" variant="outline" size="sm" class="mt-2" @click="status.loadDrift()">Try again</Button>
        <ul v-if="status.drift?.length" aria-label="Dossiers">
          <DossierRow v-for="entry in status.drift" :key="entry.name" :entry="entry" />
        </ul>
      </TabsContent>
      <TabsContent value="reviews">
        <p>{{ UNAVAILABLE }}</p>
      </TabsContent>
    </Tabs>
    <div class="flex gap-4 self-start text-sm">
      <RouterLink to="/corpus/topics/table" data-topics-link class="underline underline-offset-4">Topics</RouterLink>
    </div>
    <ConfirmBind v-if="chosen.draft" v-model:open="confirming" :draft="chosen.draft" :title="chosen.title" />
  </section>
</template>
