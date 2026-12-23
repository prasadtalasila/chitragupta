<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { useRoute } from "vue-router";

import CitationsView from "@/citations/CitationsView.vue";
import CorpusIcons from "@/corpus/CorpusIcons.vue";
import CorpusMenu from "@/corpus/CorpusMenu.vue";
import PapersView from "@/corpus/PapersView.vue";
import { CORPUS_GROUPS, type CorpusGroup, corpusView } from "@/corpus/views";
import EnrichForm from "@/jobs/EnrichForm.vue";
import JobPanel from "@/jobs/JobPanel.vue";
import SyncForm from "@/jobs/SyncForm.vue";
import PaneSection from "@/panes/PaneSection.vue";
import RunsView from "@/runs/RunsView.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useShellStore } from "@/stores/shell";
import TokensPage from "@/tokens/TokensPage.vue";
import TopicsView from "@/topics/TopicsView.vue";
import UsageView from "@/usage/UsageView.vue";

const QueryTabs = defineAsyncComponent(() => import("@/query/QueryTabs.vue"));
const QueryView = defineAsyncComponent(() => import("@/query/QueryView.vue"));

const route = useRoute();
const shell = useShellStore();
const only = ref<CorpusGroup | null>(null);
const view = computed(() => corpusView(route.meta.view));
const title = computed(() => {
  const { group, label } = view.value;
  return group === "topics" || group === "citations" ? `${CORPUS_GROUPS.find((found) => found.id === group)!.label} · ${label}` : label;
});

watch(
  () => shell.corpusDrawerOpen,
  (open) => {
    if (!open) only.value = null;
  },
);

function openGroup(group: CorpusGroup): void {
  only.value = group;
  shell.corpusDrawerOpen = true;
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
        <TopicsView v-else-if="view.topics" :view="view.topics" />
        <CitationsView v-else-if="view.citations" :view="view.citations" />
        <UsageView v-else-if="view.kind === 'usage'" />
        <TokensPage v-else-if="view.kind === 'tokens'" />
        <JobPanel v-else-if="view.kind === 'job'" class="max-w-xl">
          <SyncForm v-if="view.id === 'sync'" />
          <EnrichForm v-else />
        </JobPanel>
        <RunsView v-else :key="view.id" :runs="view.runs" :fixed="{}" :title="view.label" class="max-w-2xl" />
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
