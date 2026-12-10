<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { ReviewReport } from "@/api/generated/api/review-files";
import { ageOf } from "@/landing/age";
import { draftUrl } from "@/lib/draftUrls";
import { cn } from "@/lib/utils";
import { useLayoutStore } from "@/stores/layout";

import { kindLabel } from "./kinds";

defineProps<{ reports: readonly ReviewReport[]; current: string | null; draftKey: string }>();
const emit = defineEmits<{ choose: [kind: string] }>();
const layout = useLayoutStore();
</script>

<template>
  <nav aria-label="Review reports" class="flex h-full min-h-0 flex-col gap-2">
    <ul class="flex flex-col gap-0.5">
      <li v-for="report in reports" :key="report.kind">
        <button
          type="button"
          :data-review-kind="report.kind"
          :aria-current="report.kind === current || undefined"
          :class="cn('hover:bg-accent aria-[current]:bg-accent flex w-full items-center justify-between gap-2 rounded-sm px-2 py-1 text-start', layout.tier === 'narrow' && 'min-h-11')"
          @click="emit('choose', report.kind)"
        >
          <span data-part="label" class="text-sm font-medium">{{ kindLabel(report.kind) }}</span>
          <span class="text-muted-foreground text-xs">{{ report.modified ? ageOf(report.modified) : "not run" }}</span>
        </button>
      </li>
    </ul>
    <RouterLink data-open-draft :to="draftUrl(draftKey)" class="mt-auto self-start rounded-md border px-2 py-1 text-xs underline-offset-2 hover:underline">Open the draft ▸</RouterLink>
  </nav>
</template>
