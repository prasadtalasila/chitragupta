<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { ActivityRow } from "@/api/generated/review/activity";
import { draftUrl } from "@/lib/draftUrls";

import { dayLabel } from "./ask";
import { agendaLabel, changeSource, CURRENT, FAILING, gateLabel, ONE_LINE, PLAIN, STALE } from "./marks";
import ReportChip from "./ReportChip.vue";

defineProps<{ rows: readonly ActivityRow[]; cards: boolean }>();

function gateClass(row: ActivityRow): string {
  if (row.gate === "pass") return CURRENT;
  return row.gate === "fail" ? FAILING : PLAIN;
}
</script>

<template>
  <ul v-if="cards" data-activity-cards class="flex flex-col gap-2">
    <li v-for="row in rows" :key="row.dossier" data-activity-row class="flex flex-col gap-1.5 rounded-lg border p-3">
      <RouterLink :to="draftUrl(row.dossier)" class="font-semibold break-words underline-offset-2 hover:underline">{{ row.dossier }}</RouterLink>
      <span class="text-muted-foreground text-xs">{{ row.genre ?? "no genre" }} · changed {{ dayLabel(row.last_change.date) }}<template v-if="row.last_change.date"> ({{ changeSource(row) }})</template></span>
      <span v-if="row.step_reason" data-step-reason class="text-muted-foreground text-xs">{{ row.step_reason }}</span>
      <div class="flex flex-wrap gap-1.5">
        <span :class="PLAIN">{{ row.step_label ?? "no steps" }}</span>
        <span :class="gateClass(row)">{{ gateLabel(row) }}</span>
        <span v-if="agendaLabel(row)" :class="row.agenda_stale ? STALE : PLAIN">{{ agendaLabel(row) }}</span>
      </div>
      <div v-if="row.reports.length" class="flex flex-wrap gap-1.5">
        <ReportChip v-for="report in row.reports" :key="report.kind" :dossier="row.dossier" :report="report" />
      </div>
      <span v-else class="text-muted-foreground text-xs">No reviews filed</span>
    </li>
  </ul>
  <div v-else class="overflow-x-auto rounded-lg border">
    <table data-activity-table class="w-full text-sm">
      <caption class="sr-only">Each draft's last change, step, citations, agenda and review reports</caption>
      <thead>
        <tr class="text-muted-foreground border-b text-left text-xs">
          <th scope="col" class="p-3 font-semibold">Draft</th>
          <th scope="col" class="p-3 font-semibold">Last change</th>
          <th scope="col" class="p-3 font-semibold">Step</th>
          <th scope="col" class="p-3 font-semibold">Citations</th>
          <th scope="col" class="p-3 font-semibold">Agenda</th>
          <th scope="col" class="p-3 font-semibold">Review reports</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.dossier" data-activity-row class="border-b align-top last:border-b-0">
          <td class="p-3">
            <RouterLink :to="draftUrl(row.dossier)" class="font-semibold break-words underline-offset-2 hover:underline">{{ row.dossier }}</RouterLink>
            <div class="text-muted-foreground text-xs">{{ row.genre ?? "no genre" }}</div>
          </td>
          <td class="p-3 whitespace-nowrap">
            {{ dayLabel(row.last_change.date) }}
            <div v-if="row.last_change.date" class="text-muted-foreground text-xs">{{ changeSource(row) }}</div>
          </td>
          <td class="p-3">
            <span data-step-pill :class="[PLAIN, ONE_LINE]" :title="row.step_reason ?? undefined">{{ row.step_label ?? "no steps" }}</span>
          </td>
          <td class="p-3"><span data-gate-pill :class="[gateClass(row), ONE_LINE]">{{ gateLabel(row) }}</span></td>
          <td class="p-3">
            <span v-if="agendaLabel(row)" data-agenda-pill :class="[row.agenda_stale ? STALE : PLAIN, ONE_LINE]">{{ agendaLabel(row) }}</span>
            <span v-else class="text-muted-foreground text-xs">none filed</span>
          </td>
          <td class="p-3">
            <div v-if="row.reports.length" class="flex flex-wrap gap-1.5">
              <ReportChip v-for="report in row.reports" :key="report.kind" :dossier="row.dossier" :report="report" />
            </div>
            <span v-else class="text-muted-foreground text-xs">none filed</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
