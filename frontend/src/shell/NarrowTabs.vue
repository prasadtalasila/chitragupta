<script setup lang="ts">
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import ConsolePane from "@/console/ConsolePane.vue";
import CountBadge from "@/search/CountBadge.vue";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import AgentHost from "./AgentHost.vue";
import { hostId } from "./panes";
import StatusBar from "./StatusBar.vue";
import { ownTab, type Screen, SCREENS, type Tab, TAB_TITLES } from "./screens";

const props = defineProps<{ screen: Screen }>();
const route = useRoute();
const router = useRouter();
const agent = useAgentStore();
const layout = useLayoutStore();
const shell = useShellStore();

const own = computed<Tab>(() => ownTab(props.screen));
const second = computed(() => SCREENS[props.screen].second);

const start = computed(() => SCREENS[props.screen].start ?? own.value);
const mine = computed(() => ["agent", own.value, second.value].filter(Boolean) as Tab[]);

// Home and Corpus are links between screens; the Agent is a tab of every screen, so its pane is never remounted.
const tab = computed({
  get: (): Tab => mine.value.find((found) => found === route.query.pane) ?? start.value,
  set: (chosen: Tab) => {
    if (mine.value.includes(chosen)) void router.replace({ path: route.path, query: { ...route.query, pane: chosen === start.value ? undefined : chosen } });
    else void router.push(chosen === "home" ? "/" : shell.explorerPath);
  },
});
</script>

<template>
  <Tabs v-model="tab" :unmount-on-hide="false" class="h-full gap-0">
    <TabsContent :value="own" class="min-h-0">
      <slot />
    </TabsContent>
    <TabsContent v-if="second" :value="second" class="min-h-0">
      <slot name="second" />
    </TabsContent>
    <TabsContent value="agent" class="min-h-0">
      <AgentHost :id="hostId(screen, layout.tier, 'agent')" />
    </TabsContent>
    <ConsolePane />
    <StatusBar />
    <TabsList aria-label="Screens" class="h-auto w-full shrink-0 rounded-none border-t">
      <TabsTrigger v-for="name in SCREENS[screen].tabs" :key="name" :value="name">{{ TAB_TITLES[name] }}<CountBadge v-if="name === 'agent'" pane="agent" /><template v-if="name === 'agent' && agent.waiting">
        <span data-waiting-dot aria-hidden="true" class="bg-foreground size-2 rounded-full" />
        <span class="sr-only"> (waiting for you)</span>
      </template></TabsTrigger>
    </TabsList>
  </Tabs>
</template>
