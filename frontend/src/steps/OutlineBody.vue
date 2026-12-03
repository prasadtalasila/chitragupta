<script setup lang="ts">
import { ArrowLeft, PanelLeftOpen } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import CorpusPane from "@/panes/CorpusPane.vue";
import PaneSection from "@/panes/PaneSection.vue";
import { useLayoutStore } from "@/stores/layout";

// Loaded when a paper is first opened here, as the reader screen loads it.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const drawer = ref(false);
const paper = computed(() => (typeof route.query.paper === "string" && route.query.paper ? route.query.paper : null));

function openPaper(citekey: string): void {
  drawer.value = false;
  void router.replace({ path: route.path, query: { ...route.query, paper: citekey } });
}

function closePaper(): void {
  void router.replace({ path: route.path, query: { ...route.query, paper: undefined } });
}
</script>

<template>
  <div v-if="layout.tier === 'narrow'" class="h-[70dvh]">
    <PaneSection v-if="paper" pane="paper" title="Paper">
      <template #start>
        <Button variant="outline" size="sm" aria-label="Back to the corpus" @click="closePaper"><ArrowLeft aria-hidden="true" /></Button>
      </template>
      <PaperReader :citekey="paper" />
    </PaneSection>
    <CorpusPane v-else :open-paper="openPaper" :open-key="paper" />
  </div>
  <div v-else class="grid h-[70dvh] gap-2" :class="layout.tier === 'wide' ? 'grid-cols-[260px_minmax(0,1fr)]' : 'grid-cols-1'">
    <CorpusPane v-if="layout.tier === 'wide'" :open-paper="openPaper" :open-key="paper" />
    <PaneSection pane="paper" title="Paper">
      <template v-if="layout.tier === 'medium'" #start>
        <Button variant="outline" size="sm" @click="drawer = true"><PanelLeftOpen aria-hidden="true" />Corpus</Button>
      </template>
      <PaperReader v-if="paper" :citekey="paper" />
      <p v-else>Choose a paper in the Corpus list.</p>
    </PaneSection>
  </div>
  <Sheet v-if="layout.tier === 'medium'" v-model:open="drawer">
    <SheetContent side="left" class="gap-0 p-0">
      <SheetTitle class="sr-only">Corpus</SheetTitle>
      <SheetDescription class="sr-only">The Corpus pane, in a drawer.</SheetDescription>
      <CorpusPane :open-paper="openPaper" :open-key="paper" />
    </SheetContent>
  </Sheet>
</template>
