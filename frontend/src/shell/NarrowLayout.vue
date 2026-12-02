<script setup lang="ts">
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { hostId, type Pane, paneOf, PANES, TITLES } from "./panes";

const route = useRoute();
const router = useRouter();

// The route's query holds the tab, so a pane is linkable (#1261, decision 15).
const tab = computed({
  get: () => paneOf(route.query.pane),
  set: (pane) => void router.replace({ query: { ...route.query, pane: pane as Pane } }),
});
</script>

<template>
  <Tabs v-model="tab" :unmount-on-hide="false" class="h-full gap-0">
    <TabsContent v-for="pane in PANES" :key="pane" :value="pane" class="min-h-0">
      <div :id="hostId('narrow', pane)" class="h-full" />
    </TabsContent>
    <TabsList aria-label="Panes" class="h-auto w-full shrink-0 rounded-none border-t">
      <TabsTrigger v-for="pane in PANES" :key="pane" :value="pane">{{ TITLES[pane] }}</TabsTrigger>
    </TabsList>
  </Tabs>
</template>
