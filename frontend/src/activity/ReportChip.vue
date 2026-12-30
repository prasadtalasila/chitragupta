<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { ReportFile } from "@/api/generated/review/activity";
import { reportAt } from "@/lib/draftUrls";

import { dayOf } from "./ask";
import { CURRENT, STALE } from "./marks";

const props = defineProps<{ dossier: string; report: ReportFile }>();
// A reader report is as old as its oldest reading, and a card or an earlier chapter puts it out of date too.
const day = computed(() => dayOf(props.report.read ?? props.report.modified));
const says = computed(() => {
  const { kind, read, stale } = props.report;
  if (kind !== "reader") return stale ? `Older than the draft: filed ${day.value}` : `Filed ${day.value}, after the draft's last save`;
  const when = `${read ? "read" : "filed"} ${day.value}`;
  return stale ? `The draft, a card or an earlier chapter changed since: ${when}` : `${read ? "Read" : "Filed"} ${day.value}, and nothing it was read against changed since`;
});
</script>

<template>
  <!-- The link keeps the narrow tier's 44px target; the pill inside it is one line tall. -->
  <RouterLink
    :to="reportAt(dossier, report.kind)"
    data-report-chip
    :data-stale="report.stale || undefined"
    class="group inline-flex items-center"
    :title="says"
  ><span data-pill :class="[report.stale ? STALE : CURRENT, 'whitespace-nowrap underline-offset-2 group-hover:underline']">{{ report.kind }}<template v-if="report.stale"> · {{ day }}</template></span></RouterLink>
</template>
