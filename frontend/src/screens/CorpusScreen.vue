<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { useRoute } from "vue-router";

import CitationsView from "@/citations/CitationsView.vue";
import CorpusIcons from "@/corpus/CorpusIcons.vue";
import CorpusMenu from "@/corpus/CorpusMenu.vue";
import PapersView from "@/corpus/PapersView.vue";
import { type CorpusGroup, corpusView, entryOf } from "@/corpus/views";
import JobPanel from "@/jobs/JobPanel.vue";
import PaneSection from "@/panes/PaneSection.vue";
import RunsView from "@/runs/RunsView.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useSidePane } from "@/shell/useSidePane";
import { useShellStore } from "@/stores/shell";
import TokensPage from "@/tokens/TokensPage.vue";
import TopicsView from "@/topics/TopicsView.vue";
import UsageView from "@/usage/UsageView.vue";

const QueryTabs = defineAsyncComponent(() => import("@/query/QueryTabs.vue"));
const QueryView = defineAsyncComponent(() => import("@/query/QueryView.vue"));
const AskView = defineAsyncComponent(() => import("@/questions/AskView.vue"));

const route = useRoute();
const shell = useShellStore();
const side = useSidePane();
const only = ref<CorpusGroup | null>(null);
const view = computed(() => corpusView(route.meta.view));
const title = computed(() => entryOf(view.value).label);

watch(
  view,
  (now) => {
    shell.lastView[entryOf(now).id] = now.id;
  },
  { immediate: true },
);

watch(
  () => shell.corpusDrawerOpen,
  (open) => {
    if (!open) only.value = null;
  },
);

function openGroup(group: CorpusGroup): void {
  if (!side.beside.value) only.value = group;
  void side.open(group);
}
</script>

<template>
  <ScreenLayout screen="corpus" side-title="Corpus">
    <template #side>
      <PaneSection pane="menu" title="Corpus">
        <template #end><PaneCollapse pane="menu" class="ms-auto" /></template>
        <CorpusMenu :current="view" :only="only" @chosen="shell.corpusDrawerOpen = false" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="menu" title="Corpus">
        <CorpusMenu :current="view" />
      </PaneSection>
    </template>
    <template #strip>
      <CorpusIcons :current="view.group" @open="openGroup" />
    </template>
    <template #flex>
      <PaneSection pane="view" :title="title" lead>
        <template v-if="view.kind === 'query'" #end><QueryTabs /></template>
        <PapersView v-if="view.kind === 'papers'" :key="view.id" :ledger="view.id === 'ledger'" />
        <QueryView v-else-if="view.kind === 'query'" />
        <AskView v-else-if="view.kind === 'questions'" />
        <TopicsView v-else-if="view.topics" :view="view.topics" />
        <CitationsView v-else-if="view.citations" :view="view.citations" />
        <UsageView v-else-if="view.kind === 'usage'" />
        <TokensPage v-else-if="view.kind === 'tokens'" />
        <JobPanel v-else-if="view.kind === 'job'" class="max-w-4xl" />
        <RunsView v-else :key="view.id" :runs="view.runs" :fixed="{}" :title="view.label" class="max-w-2xl" />
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
