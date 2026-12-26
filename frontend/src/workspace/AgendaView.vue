<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { getReviewFiles } from "@/api/reviewFiles";
import { writeProblem } from "@/api/problems";
import OnlyPaper from "@/checks/OnlyPaper.vue";
import ReadReport from "@/checks/ReadReport.vue";
import { Button } from "@/components/ui/button";
import { focusOf } from "@/document/focus";
import RunsView from "@/runs/RunsView.vue";
import AgendaList from "@/steps/AgendaList.vue";

import type { Step } from "./catalogue";

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null }>();
const emit = defineEmits<{ changed: [] }>();
const route = useRoute();
const only = computed(() => focusOf(route.query)?.key);
const whole = ref(false);
const text = ref<string | null>(null);
const unread = ref("");
let asked = 0;
const agenda = computed(() => props.entry?.agenda ?? null);
// The baseline is the payload's own filed agenda, never a path the page composes; with none filed there is nothing to recheck.
const runs = computed(() => props.step.runs.filter((run) => agenda.value || run !== "POST /api/review/agenda/baseline"));
const fixed = computed(() => ({ draft: props.draft, ...(agenda.value ? { baseline: agenda.value.path } : {}) }));

// The payload names the agenda's data file; the server names its text beside it.
watch(
  () => [props.draft, agenda.value?.filed_at] as const,
  async ([draft, filed], before) => {
    const mine = ++asked;
    if (draft !== before?.[0]) [text.value, whole.value] = [null, false];
    unread.value = "";
    if (!filed) return void (text.value = null);
    try {
      const { reports } = await getReviewFiles(draft);
      if (mine === asked) text.value = reports.find((report) => report.kind === "agenda")?.md ?? null;
    } catch (error) {
      if (mine === asked) unread.value = writeProblem(error);
    }
  },
  { immediate: true },
);
</script>

<template>
  <div class="flex flex-col gap-4">
    <RunsView :key="runs.length" :runs="runs" :fixed="fixed" :title="step.label" @wrote="emit('changed')" />
    <section aria-label="Filed agenda" class="flex flex-col gap-2">
      <p v-if="agenda" class="text-muted-foreground text-xs">
        Filed {{ agenda.filed_at }}.<template v-if="agenda.older_than_draft"> The draft changed after this agenda was filed.</template>
      </p>
      <p v-if="unread" role="alert" class="text-destructive text-sm">{{ unread }}</p>
      <template v-if="text">
        <Button data-read-report size="sm" variant="outline" class="self-start" :aria-expanded="whole" @click="whole = !whole">{{ whole ? "Close the report" : "Read the report" }}</Button>
        <template v-if="whole">
          <OnlyPaper v-if="only" :only="only" class="self-start" />
          <ReadReport :draft="draft" name="Agenda" :path="text" :modified="agenda!.filed_at" :only="only" />
        </template>
      </template>
      <AgendaList :agenda="agenda" :draft="draft" @accepted="emit('changed')" />
    </section>
  </div>
</template>
