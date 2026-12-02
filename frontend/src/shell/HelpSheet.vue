<script setup lang="ts">
import { onMounted, ref } from "vue";

import { getAsset } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useHelp } from "@/composables/useHelp";
import { type HelpEntry, isContents, titleOf } from "@/help/contents";
import { useShellStore } from "@/stores/shell";

import HelpArticle from "./HelpArticle.vue";
import HelpContents from "./HelpContents.vue";

const help = useHelp();
const shell = useShellStore();
const contents = ref<HelpEntry[] | null>(null);
const problem = ref("");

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
      <div class="min-h-0 flex-1 overflow-y-auto pe-2">
        <p v-if="problem" role="alert">{{ problem }}</p>
        <p v-else-if="contents === null">Loading…</p>
        <HelpArticle v-else-if="help.slug.value" :slug="help.slug.value" :title="titleOf(contents, help.slug.value)" />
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
