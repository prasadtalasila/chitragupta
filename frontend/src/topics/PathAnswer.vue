<script setup lang="ts">
import type { DiscoverPath } from "@/api/generated/corpus/discover";

import PaperLink from "./PaperLink.vue";
import { PATH_TITLES } from "./query";

// The core refuses `--path` with `--origins`, so a path is walked over every topic and its hops are marked here:
// `outside` says whether the Nodes filter leaves a topic out.
defineProps<{ answer: DiscoverPath; between: readonly string[]; outside: (label: string) => boolean }>();
</script>

<template>
  <p class="text-muted-foreground">{{ between.join(" → ") }} · {{ answer.hops.length }} hop{{ answer.hops.length === 1 ? "" : "s" }}, each with its evidence</p>
  <ol data-path-hops class="flex flex-col gap-2">
    <li v-for="hop in answer.hops" :key="hop.index" class="rounded-md border p-2">
      <p class="font-medium">{{ hop.a }} → {{ hop.b }} <span class="text-muted-foreground">({{ hop.strength.toFixed(2) }})</span></p>
      <p v-if="outside(hop.a) || outside(hop.b)" data-outside class="text-muted-foreground">This hop leaves the Nodes filter.</p>
      <ul class="mt-1 flex flex-wrap gap-1">
        <li v-for="(citekey, at) in hop.evidence" :key="`${citekey}-${at}`"><PaperLink :citekey="citekey" /></li>
      </ul>
    </li>
  </ol>
  <p v-if="!answer.hops.length" data-no-path>No path over {{ PATH_TITLES[answer.family] }} between {{ between.join(" and ") }}. That is an answer.</p>
</template>
