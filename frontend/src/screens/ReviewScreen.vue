<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ReviewReport } from "@/api/generated/api/review-files";
import { getOutput } from "@/api/outputs";
import { loadProblem } from "@/api/problems";
import { getReviewFiles } from "@/api/reviewFiles";
import { Button } from "@/components/ui/button";
import { useDraftKey } from "@/composables/useDraftKey";
import { focusOf } from "@/document/focus";
import { draftUrl } from "@/lib/draftUrls";
import PaneSection from "@/panes/PaneSection.vue";
import { commandFor, kindLabel } from "@/review/kinds";
import ReviewList from "@/review/ReviewList.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import UsageBack from "@/usage/UsageBack.vue";

// Loaded on the first report: markdown-it and KaTeX stay out of the initial JS.
const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));

const OFFLINE = "The server is not answering.";

const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const shell = useShellStore();
const reports = ref<ReviewReport[] | null>(null);
const problem = ref<string | null>(null);
const text = ref<string | null>(null);
const failed = ref<string | null>(null);
const matched = ref<number | null>(null);

const run = (report: ReviewReport): boolean => Boolean(report.md || report.json);
const first = computed(() => reports.value?.find((found) => found.kind === "agenda" && run(found)) ?? reports.value?.find(run) ?? reports.value?.[0]);
const current = computed(() => (route.params.kind ? String(route.params.kind) : (first.value?.kind ?? null)));
const report = computed(() => reports.value?.find((found) => found.kind === current.value) ?? null);
const only = computed(() => focusOf(route.query)?.key);
const json = computed(() => route.query.as === "json" && Boolean(report.value?.json));
const path = computed(() => {
  const found = report.value;
  if (!found) return null;
  return json.value ? found.json : (found.md ?? found.json);
});

async function loadReports(found: string): Promise<void> {
  reports.value = null;
  problem.value = null;
  try {
    reports.value = (await getReviewFiles(found)).reports;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

const { key, draft } = useDraftKey(loadReports);

// Every review run rewrites its report, so the page reads it fresh each time and offers no edit.
watch(path, async (wanted) => {
  text.value = null;
  failed.value = null;
  if (!wanted) return;
  try {
    const read = await (await getOutput(wanted)).text();
    if (path.value === wanted) text.value = read;
  } catch (error) {
    failed.value = loadProblem(error, "list") ?? OFFLINE;
  }
});

function choose(kind: string): void {
  shell.corpusDrawerOpen = false;
  void router.replace({ path: draftUrl(key.value, "reviews", kind), query: layout.tier === "narrow" ? { pane: "report" } : {} });
}

function showAs(as: "md" | "json"): void {
  void router.replace({ path: route.path, query: { ...route.query, as: as === "json" ? "json" : undefined } });
}

function showAll(): void {
  void router.replace({ path: route.path, query: { ...route.query, key: undefined } });
}

function showList(): void {
  if (layout.sideShown && !layout.yielded) layout.setCollapsed("files", false);
  else shell.corpusDrawerOpen = true;
}
</script>

<template>
  <ScreenLayout screen="review" side-title="Review reports">
    <template #side>
      <PaneSection pane="files" title="Reviews">
        <template #end><PaneCollapse pane="files" class="ms-auto" /></template>
        <ReviewList v-if="reports" :reports="reports" :current="current" :draft-key="key" @choose="choose" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="files" title="Reviews">
        <ReviewList v-if="reports" :reports="reports" :current="current" :draft-key="key" @choose="choose" />
      </PaneSection>
    </template>
    <template #strip>
      <button
        type="button"
        aria-label="Show the review list"
        class="hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-center gap-2 py-2 outline-none focus-visible:ring-2"
        @click="showList"
      >
        <PanelLeftOpen aria-hidden="true" class="size-4" />
        <span class="text-muted-foreground text-xs font-semibold tracking-wide uppercase [writing-mode:vertical-rl]">Reviews</span>
      </button>
    </template>
    <template #flex>
      <PaneSection pane="report" :title="current ? kindLabel(current) : 'Reviews'" lead>
        <template #start><UsageBack /></template>
        <template #end>
          <div v-if="report?.md && report.json" role="group" aria-label="Show the report as" class="ms-auto flex gap-1">
            <Button size="sm" :variant="json ? 'outline' : 'default'" :aria-pressed="!json" @click="showAs('md')">.md</Button>
            <Button size="sm" :variant="json ? 'default' : 'outline'" :aria-pressed="json" @click="showAs('json')">.json</Button>
          </div>
        </template>
        <p v-if="problem" role="alert">{{ problem }}</p>
        <p v-else-if="!reports" role="status">Loading the review reports…</p>
        <div v-else-if="current && !path" class="flex flex-col items-start gap-2">
          <p>Not run yet.<template v-if="commandFor(current, draft)"> This runs it:</template></p>
          <code v-if="commandFor(current, draft)" class="bg-muted rounded px-2 py-1 font-mono text-xs break-all">{{ commandFor(current, draft) }}</code>
        </div>
        <p v-else-if="failed" role="alert">{{ failed }}</p>
        <p v-else-if="text === null" role="status">Loading the report…</p>
        <pre v-else-if="path?.endsWith('.json')" class="font-mono text-xs whitespace-pre-wrap">{{ text }}</pre>
        <div v-else class="flex h-full min-h-0 flex-col gap-2">
          <div v-if="only" class="flex shrink-0 flex-wrap items-center gap-2 text-xs">
            <button type="button" data-only-chip :aria-label="`Paper: ${only}, remove this filter`" class="bg-muted/50 hover:bg-accent focus-visible:ring-ring rounded-full border px-2.5 py-0.5 font-mono outline-none focus-visible:ring-2" @click="showAll">
              Paper: {{ only }} <span aria-hidden="true">✕</span>
            </button>
            <p v-if="matched === 0" data-only-none role="status" class="text-muted-foreground">No entry in this report names {{ only }}</p>
          </div>
          <div class="min-h-0 flex-1 rounded-md border">
            <MarkdownRead :draft="draft" :text="text" :unknown="[]" :only="only" @matched="matched = $event" />
          </div>
        </div>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
