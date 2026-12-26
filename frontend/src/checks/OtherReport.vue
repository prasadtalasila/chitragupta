<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute } from "vue-router";

import type { OtherReport } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { focusOf } from "@/document/focus";
import { ageOf } from "@/landing/age";
import { timeOf } from "@/lib/day";

import DownloadMenu from "./DownloadMenu.vue";
import OnlyPaper from "./OnlyPaper.vue";
import { kindLabel } from "./questions";
import ReadReport from "./ReadReport.vue";

const props = defineProps<{ draft: string; report: OtherReport; alone: boolean }>();
const emit = defineEmits<{ back: [] }>();
const route = useRoute();
const undownloaded = ref("");
const label = computed(() => kindLabel(props.report.kind));
const only = computed(() => focusOf(route.query)?.key);
</script>

<template>
  <section :data-check-detail="report.kind" :aria-label="label" class="flex min-w-0 flex-col items-start gap-3">
    <Button v-if="alone" data-checks-back size="sm" variant="ghost" class="-ms-3" @click="emit('back')"><span aria-hidden="true">‹</span> All checks</Button>
    <div>
      <h2 tabindex="-1" class="text-base font-semibold outline-none">{{ label }}</h2>
      <p class="text-muted-foreground">A report on file that none of this draft's checks makes.</p>
      <p v-if="report.stale" data-check-old class="text-xs text-amber-700 dark:text-amber-300">older than the draft</p>
    </div>
    <p v-if="undownloaded" role="alert" class="text-destructive">{{ undownloaded }}</p>
    <div class="flex flex-wrap items-center gap-2">
      <DownloadMenu :name="label" :files="report.files" :makes="false" :making="false" :busy="false" @failed="undownloaded = writeProblem($event, 'file')" />
      <span data-check-age :title="timeOf(report.modified!)" class="text-muted-foreground text-xs">{{ ageOf(report.modified!) }}</span>
    </div>
    <OnlyPaper v-if="only" :only="only" />
    <ReadReport v-if="report.files.md" :draft="draft" :name="label" :path="report.files.md" :modified="report.modified" :only="only" />
  </section>
</template>
