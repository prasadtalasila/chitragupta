<script setup lang="ts">
import { ArrowLeft, PanelLeftOpen } from "lucide-vue-next";
import { defineAsyncComponent } from "vue";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import CorpusPane from "@/panes/CorpusPane.vue";
import PaneSection from "@/panes/PaneSection.vue";
import CountBadge from "@/search/CountBadge.vue";
import { focusPane } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { useOutlinePaper } from "./useOutlinePaper";

// Loaded when a paper is first opened here, as the reader screen loads it.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const layout = useLayoutStore();
const shell = useShellStore();
const { paper, openPaper, closePaper } = useOutlinePaper();

async function open(citekey: string): Promise<void> {
  shell.outlineCorpusOpen = false;
  await openPaper(citekey);
}

function focusCorpus(event: Event): void {
  event.preventDefault();
  focusPane("corpus");
}
</script>

<!-- At 1200px and up the Corpus list is the screen's own panel beside this one; the reader is here. -->
<template>
  <div v-if="layout.tier === 'narrow'" class="h-[70dvh]">
    <PaneSection v-if="paper" pane="paper" title="Paper">
      <template #start>
        <Button variant="outline" size="sm" aria-label="Back to the corpus" @click="closePaper"><ArrowLeft aria-hidden="true" /></Button>
      </template>
      <PaperReader :citekey="paper" />
    </PaneSection>
    <CorpusPane v-else :open-paper="open" :open-key="paper" />
  </div>
  <div v-else class="h-[70dvh]">
    <PaneSection pane="paper" title="Paper">
      <template v-if="layout.tier === 'medium'" #start>
        <Button variant="outline" size="sm" @click="shell.outlineCorpusOpen = true"><PanelLeftOpen aria-hidden="true" />Corpus<CountBadge pane="corpus" /></Button>
      </template>
      <PaperReader v-if="paper" :citekey="paper" />
      <p v-else>Choose a paper in the Corpus list.</p>
    </PaneSection>
  </div>
  <Sheet v-if="layout.tier === 'medium'" v-model:open="shell.outlineCorpusOpen" :unmount-on-hide="false">
    <SheetContent side="left" keep-mounted class="gap-0 p-0" @open-auto-focus="focusCorpus">
      <SheetTitle class="sr-only">Corpus</SheetTitle>
      <SheetDescription class="sr-only">The Corpus pane, in a drawer.</SheetDescription>
      <CorpusPane :open-paper="open" :open-key="paper" />
    </SheetContent>
  </Sheet>
</template>
