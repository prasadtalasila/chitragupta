<script setup lang="ts">
import type { SkeletonItem } from "@/skeleton/rows";

import type { SkeletonRow } from "./context";

const TITLES: Record<SkeletonItem["kind"], string> = {
  claim: "Claim without a source",
  pick: "Pick not used",
  reworded: "Reworded, or cut?",
  heading: "Heading differs",
  objective: "Objective with no section",
  support: "Point without support",
  unread: "Not read as a point",
};

function about(item: SkeletonItem): string {
  if (item.kind === "claim") return "from your outline";
  if (item.kind === "pick") return [item.pick.citekey, item.pick.page === null ? null : `p. ${item.pick.page}`].filter(Boolean).join(", ");
  return item.kind === "objective" ? `Objective ${item.number}` : "";
}

defineProps<{ row: SkeletonRow }>();
</script>

<template>
  <span class="min-w-0 break-words">
    <span class="text-skeleton-foreground font-semibold">{{ TITLES[row.item.kind] }}</span>
    <span v-if="about(row.item)" class="text-muted-foreground"> · {{ about(row.item) }}</span>
  </span>
</template>
