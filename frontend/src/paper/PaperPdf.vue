<script setup lang="ts">
import { computed, inject, onMounted, ref, useId } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import { getCited } from "@/api/paperPdf";
import { digestOf } from "@/api/picks";
import { Button } from "@/components/ui/button";
import { useAskAgent } from "@/composables/useAskAgent";
import PickButton from "@/outline/PickButton.vue";
import { OUTLINE } from "@/outline/useOutline";
import type { Box } from "@/outputs/pdfPoints";
import PdfView from "@/outputs/PdfView.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useShellStore } from "@/stores/shell";

import { WHOLE } from "./labels";
import { lineOf } from "./pdfChoice";
import { usePdfChoice } from "./usePdfChoice";

// `start`: the page to open at. `cited`: the passage a card names, outlined on its page.
const props = defineProps<{ citekey: string; payload: PaperPayload; blob: Blob; changed: boolean; start: number; cited: number | null }>();
const shell = useShellStore();
const outline = inject(OUTLINE, null);
const ask = useAskAgent();
const says = useId();
const { choice, onChosen, onPage } = usePdfChoice(props);
const index = computed(() => (choice.value.state === "one" ? choice.value.index : null));
const passage = computed(() => (index.value === null ? null : props.payload.passages[index.value]!));
const line = computed(() => lineOf(choice.value, props.payload));
const picked = computed(() => shell.picked[`${props.citekey}#${index.value}`]);
const place = ref<{ page: number; box: Box } | null>(null);

// A cited passage with no place is only opened at its page.
onMounted(async () => {
  if (props.cited === null || props.changed) return;
  try {
    const found = await getCited(props.citekey, await digestOf(props.payload.passages[props.cited]!.text));
    const page = found.passages[0]?.page;
    if (found.box && page) place.value = { page, box: found.box as unknown as Box };
  } catch {
    place.value = null;
  }
});
</script>

<template>
  <div class="flex min-h-80 flex-1 flex-col">
    <div class="mb-2 flex shrink-0 flex-wrap items-center gap-2">
      <template v-if="passage">
        <PickButton v-if="outline" :outline="outline" :blocked="passage.quotable ? null : WHOLE" @pick="outline.pick(citekey, index!, passage.text)" />
        <Button variant="outline" size="sm" @click="ask(payload, index!)">Ask agent</Button>
      </template>
      <template v-else>
        <UnavailableButton v-if="outline" :why="line" :said="says" data-pick>{{ outline.section.value ? `Pick → ${outline.section.value}` : "Pick" }}</UnavailableButton>
        <UnavailableButton :why="line" :said="says">Ask agent</UnavailableButton>
      </template>
      <!-- A row of its own: were it beside the buttons, a longer line would wrap and move the page under the pointer. -->
      <p class="min-h-4 basis-full text-xs">
        <span :id="says" data-pdf-choice aria-live="polite" class="text-muted-foreground">{{ line }}</span>
        <span v-if="picked" data-picked> · {{ picked }}</span>
      </p>
    </div>
    <PdfView :blob="blob" :start="start" fitted :outline="place" @chosen="onChosen" @page="onPage" />
  </div>
</template>
