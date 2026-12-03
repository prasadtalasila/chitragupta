<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";
import { computed, defineAsyncComponent } from "vue";
import { useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import CountBadge from "@/search/CountBadge.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import PaneSection from "./PaneSection.vue";

// Loaded when a paper is first opened, with its windowed list, to keep them out of the initial JS.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const layout = useLayoutStore();
const shell = useShellStore();
const route = useRoute();
const citekey = computed(() => (typeof route.params.citekey === "string" ? route.params.citekey : null));
</script>

<template>
  <PaneSection pane="paper" title="Paper" lead>
    <template #start>
      <Button
        v-if="layout.tier === 'medium'"
        variant="outline"
        size="sm"
        @click="shell.corpusDrawerOpen = true"
      >
        <PanelLeftOpen aria-hidden="true" />
        Corpus<CountBadge pane="corpus" />
      </Button>
    </template>
    <PaperReader v-if="citekey" :citekey="citekey" />
    <p v-else class="text-muted-foreground">No paper is open.</p>
  </PaneSection>
</template>
