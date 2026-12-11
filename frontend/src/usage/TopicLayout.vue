<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import { RouterLink } from "vue-router";

import type { DossierDiscoverPayload, TopicRow, TopicsRow } from "@/api/generated/draft/dossier/discover";
import { writeProblem } from "@/api/problems";
import { getAnswer } from "@/api/usage";

import type { UsageAsk } from "./ask";
import { topicsLink } from "./links";
import { GO } from "./parts";
import TopicMembers from "./TopicMembers.vue";

const props = defineProps<{ answer: DossierDiscoverPayload; usage: string; ask: UsageAsk }>();
const topics = computed(() => props.answer.rows as TopicsRow[]);
const open = ref<string | null>(null);
const members = reactive<Record<string, TopicRow[]>>({});
const problems = reactive<Record<string, string>>({});

function toggle(label: string): void {
  if (open.value === label) {
    open.value = null;
    return;
  }
  open.value = label;
  delete members[label];
  delete problems[label];
  getAnswer({ ...props.ask, topic: label, group: "topic" }).then(
    (found) => (members[label] = found.rows as TopicRow[]),
    (error: unknown) => (problems[label] = writeProblem(error)),
  );
}
</script>

<template>
  <TopicMembers v-if="answer.view === 'topic'" :rows="answer.rows as TopicRow[]" :usage="usage" data-layout="topic" />
  <div v-else class="border-border overflow-x-auto rounded-lg border" data-layout="topics">
    <table class="w-full text-sm">
      <caption class="sr-only">Topics and how the drafts used their papers</caption>
      <thead>
        <tr class="text-muted-foreground border-b text-left text-xs">
          <th scope="col" class="p-3 font-semibold">Topic</th>
          <th scope="col" class="p-3 font-semibold">Papers</th>
          <th scope="col" class="p-3 font-semibold">Used · rejected · unused</th>
          <th scope="col" class="p-3"><span class="sr-only">Topics screen</span></th>
        </tr>
      </thead>
      <tbody>
        <template v-for="topic in topics" :key="topic.topic">
          <tr data-topic-row class="border-b">
            <td class="p-2">
              <button type="button" class="hover:bg-accent flex items-center gap-1.5 rounded px-1 py-0.5 text-left" :aria-expanded="open === topic.topic" @click="toggle(topic.topic)">
                <span aria-hidden="true">{{ open === topic.topic ? "▾" : "▸" }}</span>
                <span data-topic-name>{{ topic.topic }}</span>
              </button>
            </td>
            <td data-members class="p-3">{{ topic.members }}</td>
            <td class="p-3">
              <div class="flex items-center gap-3">
                <div class="bg-muted flex h-2 w-32 shrink-0 overflow-hidden rounded-full" aria-hidden="true">
                  <span data-segment="used" class="bg-kept-foreground basis-0" :style="{ flexGrow: topic.used }" />
                  <span data-segment="rejected" class="bg-rejected-foreground basis-0" :style="{ flexGrow: topic.rejected }" />
                  <span data-segment="unused" class="bg-muted basis-0" :style="{ flexGrow: topic.unused }" />
                </div>
                <span data-counts class="text-muted-foreground text-xs">{{ topic.used }} · {{ topic.rejected }} · {{ topic.unused }}</span>
              </div>
            </td>
            <td class="p-3 text-right">
              <RouterLink v-if="open === topic.topic" data-open-topics :to="topicsLink(topic.topic)" :class="GO">Open in Topics</RouterLink>
            </td>
          </tr>
          <tr v-if="open === topic.topic" class="border-b">
            <td colspan="4" class="bg-muted/40 p-3">
              <p v-if="problems[topic.topic]" role="alert" class="text-destructive text-sm">{{ problems[topic.topic] }}</p>
              <TopicMembers v-else-if="members[topic.topic]" :rows="members[topic.topic]!" :usage="usage" />
              <p v-else class="text-muted-foreground text-sm">Loading the topic's papers…</p>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <div data-topics-legend class="text-muted-foreground flex flex-wrap items-center gap-x-4 gap-y-1 border-t p-3 text-xs">
      <span class="inline-flex items-center gap-1.5"><span class="bg-kept-foreground size-2.5 rounded-sm" aria-hidden="true" /><span data-swatch>used</span></span>
      <span class="inline-flex items-center gap-1.5"><span class="bg-rejected-foreground size-2.5 rounded-sm" aria-hidden="true" /><span data-swatch>rejected only</span></span>
      <span class="inline-flex items-center gap-1.5"><span class="bg-muted size-2.5 rounded-sm border" aria-hidden="true" /><span data-swatch>unused</span></span>
      <span>Blue chip: draft kept it. Orange chip: draft rejected it. Each chip opens that draft at the paper.</span>
    </div>
  </div>
</template>
