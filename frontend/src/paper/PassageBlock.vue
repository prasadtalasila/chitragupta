<script setup lang="ts">
import { inject } from "vue";

import type { PaperPassage } from "@/api/generated/api/paper";
import { Button } from "@/components/ui/button";
import { OUTLINE } from "@/outline/useOutline";
import PickButton from "@/outline/PickButton.vue";
import { useShellStore } from "@/stores/shell";

import { keyOf, type Placed } from "./figures";
import FormulaText from "./FormulaText.vue";
import { lineOf } from "./labels";
import PaperFigure from "./PaperFigure.vue";
import PassageText from "./PassageText.vue";

defineProps<{ passage: PaperPassage; index: number; name: string; whole: boolean; selected: boolean; citekey: string; header?: string; page?: boolean; placed?: Placed }>();
defineEmits<{ ask: [] }>();
const shell = useShellStore();
const outline = inject(OUTLINE, null);
const WHOLE = "A whole page is not quotable";
</script>

<template>
  <article
    data-passage
    :aria-label="name"
    :aria-current="selected || undefined"
    class="border-b border-l-4 px-2 py-3"
    :class="[selected ? 'border-l-primary' : 'border-l-transparent', header && 'bg-accent']"
  >
    <p v-if="header && page" data-matched class="mb-1 text-xs font-semibold">{{ header }}</p>
    <PaperFigure v-for="figure in placed?.above" :key="keyOf(figure)" :citekey="citekey" :figure="figure" />
    <p v-if="header && !page" data-matched class="mb-1 text-xs font-semibold">{{ header }}</p>
    <p v-if="!header || whole" class="mb-1 text-xs" :class="!header && 'text-muted-foreground'">
      {{ lineOf(passage) }}<template v-if="whole"> · Whole page; not quotable</template>
    </p>
    <FormulaText v-if="passage.label === 'formula'" :text="passage.text" :index="index" />
    <PassageText v-else :text="passage.text" :index="index" />
    <div v-if="selected" class="mt-2 flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" @click="$emit('ask')">Ask agent</Button>
      <PickButton v-if="outline" :outline="outline" :blocked="passage.quotable ? null : WHOLE" @pick="outline.pick(citekey, index, passage.text)" />
      <span v-if="shell.picked[`${citekey}#${index}`]" data-picked class="text-xs">{{ shell.picked[`${citekey}#${index}`] }}</span>
    </div>
    <PaperFigure v-for="figure in placed?.below" :key="keyOf(figure)" :citekey="citekey" :figure="figure" />
  </article>
</template>
