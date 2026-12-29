<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useHelp } from "@/composables/useHelp";
import HelpArticle from "@/shell/HelpArticle.vue";

const PAGE = "config";
const help = useHelp();
// A link inside the reference may lead to another page of the same bundle.
const slug = computed(() => help.slug.value || PAGE);
</script>

<template>
  <Button variant="outline" size="sm" @click="help.show(PAGE)">Help</Button>
  <Sheet :open="help.slug.value !== null" @update:open="help.hide()">
    <SheetContent side="right" class="w-full p-4 sm:max-w-2xl">
      <SheetTitle>Help</SheetTitle>
      <SheetDescription>The configuration reference that came with chitragupta.</SheetDescription>
      <div class="min-h-0 flex-1 overflow-y-auto pe-2">
        <HelpArticle :slug="slug" at="" title="Configuration" :contents="false" />
      </div>
    </SheetContent>
  </Sheet>
</template>
