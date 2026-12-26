<script setup lang="ts">
import { computed, onBeforeUnmount, watch } from "vue";
import { RouterLink } from "vue-router";

import type { LedgerRow } from "@/api/generated/corpus/ledger";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { statusWord } from "@/corpus/labels";
import { draftUrl } from "@/lib/draftUrls";
import { usePopupPaper } from "@/panes/usePopupPaper";
import { useDetailStore } from "@/stores/detail";
import { usePaperStore } from "@/stores/paper";
import { useShellStore } from "@/stores/shell";

import { citedIn, figuresLine, parseLine, REST, summaryOf } from "./lines";

const props = defineProps<{ row: LedgerRow }>();
const { read } = usePopupPaper();
const detail = useDetailStore();
const paper = usePaperStore();
const shell = useShellStore();
const fill = useFillPrompt();
const summary = computed(() => summaryOf(detail.tldr[props.row.citekey]));
const cited = computed(() => citedIn(detail.usage[props.row.citekey]));

// Each line loads once the selection has rested, so a held arrow key asks for one paper, not thirty.
let timer: ReturnType<typeof setTimeout> | undefined;
watch(
  () => props.row.citekey,
  (citekey) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (props.row.status === "parsed") void paper.prefetch(citekey);
      void detail.read("figures", citekey);
      void detail.read("tldr", citekey);
      void detail.read("usage", citekey);
    }, REST);
  },
  { immediate: true },
);
// Replaced whole by `forgetFigures`, never by a read.
watch(
  () => detail.figures,
  () => void detail.read("figures", props.row.citekey),
);
onBeforeUnmount(() => clearTimeout(timer));

function ask(): void {
  void fill(`About ${props.row.citekey} (${props.row.title ?? "no title"}):\n\n`, "Paper added to the prompt");
}

async function copy(): Promise<void> {
  const { citekey } = props.row;
  shell.said = "";
  await navigator.clipboard.writeText(citekey);
  shell.said = `Copied ${citekey}`;
}
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <div>
      <p v-if="row.authors.length">{{ row.authors.join(", ") }}</p>
      <p class="text-muted-foreground">
        <span class="font-mono">{{ row.citekey }}</span><template v-if="row.year !== null"> · {{ row.year }}</template> · {{ statusWord(row.status) }}
      </p>
    </div>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" @click="read(row.citekey)">Open paper</Button>
      <Button size="sm" variant="outline" @click="ask">Ask agent</Button>
      <Button size="sm" variant="outline" @click="copy">Copy citekey</Button>
    </div>
    <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      <dt class="text-muted-foreground">Text</dt>
      <dd data-detail-parse>{{ parseLine(row.status, paper.entries[row.citekey]) }}</dd>
      <dt class="text-muted-foreground">Figures</dt>
      <dd data-detail-figures>{{ figuresLine(detail.figures[row.citekey]) }}</dd>
      <dt class="text-muted-foreground">Cited in</dt>
      <dd data-detail-cited>
        <ul v-if="cited.drafts.length">
          <li v-for="draft in cited.drafts" :key="draft"><RouterLink :to="draftUrl(draft)" class="break-words underline underline-offset-4">{{ draft }}</RouterLink></li>
        </ul>
        <template v-if="cited.text">{{ cited.text }}</template>
      </dd>
    </dl>
    <section aria-label="Summary" data-detail-summary>
      <h4 v-if="summary.heading" class="font-semibold">{{ summary.heading }}</h4>
      <p class="whitespace-pre-line">{{ summary.text }}</p>
    </section>
  </div>
</template>
