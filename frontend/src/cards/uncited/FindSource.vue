<script setup lang="ts">
import { computed, inject } from "vue";

import type { UncitedCard } from "@/api/generated/review/uncited-cards";
import { Button } from "@/components/ui/button";

import { keyOf, UNCITED } from "./context";

const props = defineProps<{ card: UncitedCard }>();
const uncited = inject(UNCITED)!;
const found = computed(() => uncited.found[keyOf(props.card)]);
</script>

<template>
  <section v-if="found" data-find-source class="flex flex-col gap-1.5">
    <p v-if="found.hits === null" role="status" class="text-muted-foreground">Searching the corpus…</p>
    <p v-else-if="found.problem" role="alert" class="text-destructive">{{ found.problem }}</p>
    <p v-else-if="!found.hits.length" data-no-passage>No passage in the corpus matched this sentence.</p>
    <template v-else>
      <p class="font-semibold">Corpus passages for this sentence</p>
      <ol class="flex flex-col divide-y">
        <li v-for="(hit, index) in found.hits" :key="index" data-hit class="flex flex-col gap-1 py-1">
          <span class="font-semibold">{{ index + 1 }}. {{ hit.title ?? hit.citekey }}</span>
          <span data-hit-key class="text-muted-foreground">{{ hit.citekey }}<template v-if="hit.page !== null"> · p. {{ hit.page }}</template></span>
          <blockquote class="italic">“{{ hit.text }}”</blockquote>
          <Button size="xs" variant="outline" class="self-start" @click="uncited.copy(hit.citekey)">{{ uncited.copied === hit.citekey ? "Copied" : "Copy citation" }}</Button>
        </li>
      </ol>
      <p v-if="uncited.copyProblem" role="alert" class="text-destructive">{{ uncited.copyProblem }}</p>
      <p class="bg-muted/60 rounded px-1.5 py-1">
        Nothing is inserted. Copy citation copies <code>{{ uncited.citation(found.hits[0]!.citekey) }}</code>; paste it where you want it.
      </p>
    </template>
  </section>
</template>
