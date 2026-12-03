<script setup lang="ts">
import type { Component } from "vue";

import type { Tier } from "@/layout/tiers";
import CorpusPane from "@/panes/CorpusPane.vue";
import PaperPane from "@/panes/PaperPane.vue";
import MediumLayout from "@/shell/MediumLayout.vue";
import NarrowLayout from "@/shell/NarrowLayout.vue";
import { hostId } from "@/shell/panes";
import WideLayout from "@/shell/WideLayout.vue";
import { useLayoutStore } from "@/stores/layout";

const LAYOUTS: Readonly<Record<Tier, Component>> = { wide: WideLayout, medium: MediumLayout, narrow: NarrowLayout };

const layout = useLayoutStore();
</script>

<template>
  <component :is="LAYOUTS[layout.tier]" />
  <Teleport defer :to="`#${hostId('workspace', layout.tier, 'corpus')}`"><CorpusPane /></Teleport>
  <Teleport defer :to="`#${hostId('workspace', layout.tier, 'paper')}`"><PaperPane /></Teleport>
</template>
