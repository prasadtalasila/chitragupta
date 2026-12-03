<script setup lang="ts">
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import CountBadge from "@/search/CountBadge.vue";
import { useAgentStore } from "@/stores/agent";

import { hostId, type Pane, paneOf, PANES, TITLES } from "./panes";
import StatusBar from "./StatusBar.vue";

const route = useRoute();
const router = useRouter();
const agent = useAgentStore();

// The route's query holds the tab, so a pane is linkable (#1261, decision 15).
const tab = computed({
  get: () => paneOf(route.query.pane),
  set: (pane) => void router.replace({ query: { ...route.query, pane: pane as Pane } }),
});
</script>

<template>
  <Tabs v-model="tab" :unmount-on-hide="false" class="h-full gap-0">
    <TabsContent v-for="pane in PANES" :key="pane" :value="pane" class="min-h-0">
      <div :id="hostId('workspace', 'narrow', pane)" class="h-full" />
    </TabsContent>
    <StatusBar />
    <TabsList aria-label="Panes" class="h-auto w-full shrink-0 rounded-none border-t">
      <TabsTrigger v-for="pane in PANES" :key="pane" :value="pane">{{ TITLES[pane] }}<CountBadge :pane="pane" /><template v-if="pane === 'agent' && agent.waiting">
        <span data-waiting-dot aria-hidden="true" class="bg-foreground size-2 rounded-full" />
        <span class="sr-only"> (waiting for you)</span>
      </template></TabsTrigger>
    </TabsList>
  </Tabs>
</template>
