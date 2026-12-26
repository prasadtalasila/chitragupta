<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { getAsset } from "@/api/client";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { HERE, useHelp } from "@/composables/useHelp";
import { type HelpEntry, isContents, titleOf } from "@/help/contents";
import { helpFor } from "@/help/pages";
import { useShellStore } from "@/stores/shell";

import HelpArticle from "./HelpArticle.vue";
import HelpContents from "./HelpContents.vue";

const help = useHelp();
const shell = useShellStore();
const contents = ref<HelpEntry[] | null>(null);
const problem = ref("");
const route = useRoute();
const here = computed(() => help.slug.value === HERE);
const place = computed(() => (here.value ? helpFor(route) : { slug: help.slug.value, at: "" }));

onMounted(async () => {
  try {
    contents.value = await getAsset("help/index.json", isContents);
  } catch (error) {
    problem.value = `The help pages could not be loaded (${(error as Error).message}).`;
  }
});

function showShortcuts(): void {
  void help.hide();
  shell.shortcutsOpen = true;
}
</script>

<template>
  <!-- No trigger opens it, so it only ever asks to close. -->
  <Sheet :open="help.slug.value !== null" @update:open="help.hide()">
    <SheetContent side="right" class="w-full p-4 sm:max-w-2xl">
      <SheetTitle>Help</SheetTitle>
      <SheetDescription>The documentation that came with chitragupta, read from this server.</SheetDescription>
      <div role="group" aria-label="Help shown" class="flex shrink-0 gap-1 border-b pb-3">
        <ToggleButton :pressed="here" class="max-sm:h-11 max-sm:flex-1" @click="help.show(HERE)">This page</ToggleButton>
        <ToggleButton :pressed="!here" class="max-sm:h-11 max-sm:flex-1" @click="help.show('')">All help</ToggleButton>
      </div>
      <div class="min-h-0 flex-1 overflow-y-auto pe-2">
        <p v-if="problem" role="alert">{{ problem }}</p>
        <p v-else-if="contents === null">Loading…</p>
        <HelpArticle v-else-if="place.slug" :slug="place.slug" :at="place.at" :title="titleOf(contents, place.slug)" :contents="!here" />
        <div v-else class="space-y-3">
          <Button variant="outline" size="sm" @click="showShortcuts">Keyboard shortcuts</Button>
          <nav aria-label="Help contents">
            <HelpContents :entries="contents" />
          </nav>
        </div>
      </div>
    </SheetContent>
  </Sheet>
</template>
