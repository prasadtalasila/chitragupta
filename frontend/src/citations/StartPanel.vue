<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { useCitationsStore } from "@/stores/citations";

import { type Linked, said, startsOf } from "./around";

const props = defineProps<{ linked: readonly Linked[] }>();
const citations = useCitationsStore();
const starts = computed(() => startsOf(props.linked));
</script>

<template>
  <section aria-labelledby="citations-start" data-citations-start class="flex flex-col items-center gap-3 pt-6 text-center @2xl:pt-16">
    <h3 id="citations-start" class="text-base font-semibold">Choose a paper to draw its citations</h3>
    <p class="text-muted-foreground max-w-md text-sm">The graph shows the papers it cites and the papers that cite it, by year and by citations. Add more papers to compare them.</p>
    <template v-if="starts.length">
      <h4 class="mt-2 text-sm font-semibold">Most linked in your network</h4>
      <ul class="flex max-w-2xl flex-wrap justify-center gap-2">
        <li v-for="{ paper, links } in starts" :key="paper.id">
          <Button variant="outline" size="sm" class="max-w-full" :title="paper.title ?? undefined" @click="citations.addAround(paper.id)"><span class="truncate">{{ paper.name }}</span>{{ " " }}<span class="text-muted-foreground font-normal">{{ said(links) }}</span></Button>
        </li>
      </ul>
    </template>
  </section>
</template>
