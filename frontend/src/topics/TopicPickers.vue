<script setup lang="ts">
import { useTopicsStore } from "@/stores/topics";

import ChoicePicker, { type Choice } from "./ChoicePicker.vue";
import { SWATCH } from "./origins";
import type { Family, Origin } from "./query";

const ORIGIN_CHOICES: readonly Choice<Origin>[] = [
  { value: "seed", title: "seed", hint: "you wrote it in content/seed_topics.toml", mark: `size-2 rounded-full ${SWATCH.seed}` },
  { value: "keyword", title: "keyword", hint: "the extractor proposed it into content/keywords.toml", mark: `size-2 rounded-full ${SWATCH.keyword}` },
  { value: "corroborated", title: "corroborated", hint: "both files name it", mark: `size-2 rounded-full ${SWATCH.corroborated}` },
  { value: "emergent", title: "emergent", hint: "the topic model found it alone", mark: `size-2 rounded-full ${SWATCH.emergent}` },
];
const FAMILY_CHOICES: readonly Choice<Family>[] = [
  { value: "overlap", title: "shares papers", hint: "a shared-paper link the hypergeometric gate kept", mark: "border-muted-foreground w-4 border-t" },
  { value: "semantic", title: "semantically near", hint: "cosine nearness between topic centroids", mark: "border-muted-foreground w-4 border-t border-dashed" },
];

const topics = useTopicsStore();
</script>

<template>
  <ChoicePicker name="Nodes" noun="origins" :items="ORIGIN_CHOICES" :chosen="topics.settings.origins" :set="topics.setOrigin" />
  <ChoicePicker name="Edges" noun="families" :items="FAMILY_CHOICES" :chosen="topics.settings.families" :set="topics.setFamily" />
</template>
