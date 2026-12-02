<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";

import { Button } from "@/components/ui/button";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import PaneSection from "./PaneSection.vue";

const layout = useLayoutStore();
const shell = useShellStore();
</script>

<template>
  <PaneSection pane="paper" title="Paper">
    <template #start>
      <Button
        v-if="layout.tier === 'medium'"
        variant="outline"
        size="sm"
        @click="shell.corpusDrawerOpen = true"
      >
        <PanelLeftOpen aria-hidden="true" />
        Corpus
      </Button>
    </template>
    <p class="text-muted-foreground">Not yet available in the webapp.</p>
  </PaneSection>
</template>
