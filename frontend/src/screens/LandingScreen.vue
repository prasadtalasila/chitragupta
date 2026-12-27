<script setup lang="ts">
import { Plus } from "lucide-vue-next";
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import ContinueList from "@/landing/ContinueList.vue";
import GenreCards from "@/landing/GenreCards.vue";
import type { Genre } from "@/landing/genres";
import { useHomeRestore } from "@/landing/homeRestore";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useStatusStore } from "@/stores/status";

// Loaded on first open, to keep them out of the landing's JS.
const NewDraftDialog = defineAsyncComponent(() => import("@/landing/NewDraftDialog.vue"));
const RestoreFile = defineAsyncComponent(() => import("@/versions/RestoreFile.vue"));

const layout = useLayoutStore();
const landing = useLandingStore();
const status = useStatusStore();
const shell = useShellStore();
const genre = ref<Genre | null>(null);
const dialogOpen = ref(false);
const cardsOpen = ref(false);
// With no draft yet there is no name to make room for, so a first draft starts from the cards themselves.
const first = computed(() => landing.state === "ready" && !landing.drafts.length && !landing.books.length);
const cardsShown = computed(() => layout.homeColumns || (first.value && layout.tier !== "narrow"));

function choose(chosen: Genre): void {
  cardsOpen.value = false;
  genre.value = chosen;
  dialogOpen.value = true;
}

const { picking, picked, restoring, told, refused, written, pick, restore } = useHomeRestore();

// The cards return to the screen, so their sheet goes: one page never holds them twice.
watch(cardsShown, (shown) => {
  if (shown) cardsOpen.value = false;
});

// A screen asks again on each visit; the first visit's read is the page load's.
onMounted(() => void status.revisit());
onBeforeUnmount(() => (shell.landingNotice = null));
</script>

<template>
  <ScreenLayout screen="landing">
    <template #flex>
      <PaneSection pane="main" title="Home" lead>
        <div class="flex flex-col gap-4">
          <div v-if="shell.landingNotice" class="flex items-start gap-2 rounded-md border border-amber-500 p-2 text-sm">
            <p role="alert" class="flex-1">{{ shell.landingNotice }}</p>
            <Button variant="outline" size="xs" @click="shell.landingNotice = null">Dismiss</Button>
          </div>
          <div class="grid gap-6" :class="layout.homeColumns && 'grid-cols-[2fr_3fr]'">
            <GenreCards v-if="cardsShown" @choose="choose" />
            <ContinueList :reveal="written">
              <template #start>
                <Button v-if="!cardsShown" variant="outline" size="sm" data-new-draft @click="cardsOpen = true"><Plus aria-hidden="true" />New draft</Button>
                <span v-if="restoring" id="home-restore-waits" class="text-muted-foreground text-xs">Wait for the restore to finish.</span>
                <Button variant="outline" size="sm" data-home-restore :disabled="restoring" :aria-describedby="restoring ? 'home-restore-waits' : undefined" @click="pick">Restore from a file…</Button>
              </template>
              <template #told>
                <div v-if="told.length" data-home-restored class="rounded-md border p-2 text-sm break-words">
                  <p v-for="words in told" :key="words">{{ words }}</p>
                </div>
                <p v-if="refused" role="alert" class="text-destructive text-sm">{{ refused }}</p>
              </template>
            </ContinueList>
          </div>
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
  <RestoreFile v-if="picked" v-model:open="picking" @uploaded="restore" />
</template>
