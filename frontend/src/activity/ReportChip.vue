<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { ReportFile } from "@/api/generated/review/activity";
import { draftUrl } from "@/lib/draftUrls";

import { dayOf } from "./ask";
import { CURRENT, STALE } from "./marks";

defineProps<{ dossier: string; report: ReportFile }>();
</script>

<template>
  <!-- The link keeps the narrow tier's 44px target; the pill inside it is one line tall. -->
  <RouterLink
    :to="draftUrl(dossier, 'reviews', report.kind)"
    data-report-chip
    :data-stale="report.stale || undefined"
    class="group inline-flex items-center"
    :title="report.stale ? `Older than the draft: filed ${dayOf(report.modified)}` : `Filed ${dayOf(report.modified)}, after the draft's last save`"
  ><span data-pill :class="[report.stale ? STALE : CURRENT, 'whitespace-nowrap underline-offset-2 group-hover:underline']">{{ report.kind }}<template v-if="report.stale"> · {{ dayOf(report.modified) }}</template></span></RouterLink>
</template>
