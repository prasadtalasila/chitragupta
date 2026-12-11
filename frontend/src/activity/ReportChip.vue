<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { ReportFile } from "@/api/generated/review/activity";
import { draftUrl } from "@/lib/draftUrls";

import { dayOf } from "./ask";
import { CURRENT, STALE } from "./marks";

defineProps<{ dossier: string; report: ReportFile }>();
</script>

<template>
  <RouterLink
    :to="draftUrl(dossier, 'reviews', report.kind)"
    data-report-chip
    :data-stale="report.stale || undefined"
    :class="[report.stale ? STALE : CURRENT, 'underline-offset-2 hover:underline']"
    :title="report.stale ? `Older than the draft: filed ${dayOf(report.modified)}` : `Filed ${dayOf(report.modified)}, after the draft's last save`"
  >{{ report.kind }}<template v-if="report.stale"> · {{ dayOf(report.modified) }}</template></RouterLink>
</template>
