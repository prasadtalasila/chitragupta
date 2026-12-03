<script setup lang="ts">
import { defineAsyncComponent, onMounted, ref } from "vue";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import ContinueList from "@/landing/ContinueList.vue";
import GenreCards from "@/landing/GenreCards.vue";
import type { Genre } from "@/landing/genres";
import PaperSearch from "@/landing/PaperSearch.vue";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useLayoutStore } from "@/stores/layout";
import { useStatusStore } from "@/stores/status";

// Loaded on first open, to keep it out of the landing's JS.
const NewDraftDialog = defineAsyncComponent(() => import("@/landing/NewDraftDialog.vue"));

const layout = useLayoutStore();
const status = useStatusStore();
const genre = ref<Genre | null>(null);
const dialogOpen = ref(false);
const cardsOpen = ref(false);

function choose(chosen: Genre): void {
  cardsOpen.value = false;
  genre.value = chosen;
  dialogOpen.value = true;
}

// A screen asks again on each visit; the first visit's read is the page load's.
onMounted(() => void status.revisit());
</script>

<template>
  <ScreenLayout screen="landing">
    <template #flex>
      <PaneSection pane="main" title="Home" lead>
        <div class="flex flex-col gap-4">
          <PaperSearch />
          <div class="grid gap-6 @[720px]:grid-cols-2">
            <GenreCards v-if="layout.tier !== 'narrow'" class="order-last @[720px]:order-first" @choose="choose" />
            <ContinueList />
          </div>
          <Button v-if="layout.tier === 'narrow'" variant="outline" class="self-start" @click="cardsOpen = true">+ New</Button>
        </div>
      </PaneSection>
    </template>
  </ScreenLayout>
  <Sheet v-model:open="cardsOpen">
    <SheetContent side="bottom" class="max-h-[80dvh] overflow-y-auto p-4">
      <SheetTitle>New draft</SheetTitle>
      <SheetDescription>Choose what to write.</SheetDescription>
      <div class="@container"><GenreCards @choose="choose" /></div>
    </SheetContent>
  </Sheet>
  <NewDraftDialog v-if="genre" v-model:open="dialogOpen" :genre="genre" />
</template>
