<script setup lang="ts">
import { ArrowLeft } from "lucide-vue-next";
import { computed, onBeforeUnmount, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useExplorer } from "@/composables/useExplorer";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { statusWord } from "@/corpus/labels";
import { draftUrl } from "@/lib/draftUrls";
import IconButton from "@/shell/IconButton.vue";
import { useDetailStore } from "@/stores/detail";
import { usePaperStore } from "@/stores/paper";
import { useShellStore } from "@/stores/shell";

import { citedIn, figuresLine, parseLine, REST, summaryOf } from "./lines";

defineProps<{ back?: boolean }>();
const { explorer, open } = useExplorer();
const detail = useDetailStore();
const paper = usePaperStore();
const shell = useShellStore();
const router = useRouter();
const fill = useFillPrompt();
const row = computed(() => explorer.selected);
// Read only while a row is shown.
const summary = computed(() => summaryOf(detail.tldr[row.value!.citekey]));
const cited = computed(() => citedIn(detail.usage[row.value!.citekey]));

// Each line loads once the selection has rested, so a held arrow key asks for one paper, not thirty.
let timer: ReturnType<typeof setTimeout> | undefined;
watch(
  () => row.value?.citekey,
  (citekey) => {
    clearTimeout(timer);
    if (citekey === undefined) return;
    timer = setTimeout(() => {
      if (row.value?.status === "parsed") void paper.prefetch(citekey);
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
  () => row.value && void detail.read("figures", row.value.citekey),
);
onBeforeUnmount(() => clearTimeout(timer));

function ask(): void {
  const found = row.value!;
  void fill(`About ${found.citekey} (${found.title ?? "no title"}):\n\n`, "Paper added to the prompt");
}

async function copy(): Promise<void> {
  const citekey = row.value!.citekey;
  shell.said = "";
  await navigator.clipboard.writeText(citekey);
  shell.said = `Copied ${citekey}`;
}
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <IconButton v-if="back" label="Back to the results" class="self-start" @click="router.back()">
      <ArrowLeft aria-hidden="true" />
    </IconButton>
    <p v-if="!row" class="text-muted-foreground">Select a paper to see its details.</p>
    <template v-else>
      <div>
        <h3 class="font-semibold" data-detail-title>{{ row.title ?? row.citekey }}</h3>
        <p v-if="row.authors.length">{{ row.authors.join(", ") }}</p>
        <p class="text-muted-foreground">
          <span class="font-mono">{{ row.citekey }}</span><template v-if="row.year !== null"> · {{ row.year }}</template> · {{ statusWord(row.status) }}
        </p>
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
      <div class="flex flex-wrap gap-2">
        <Button size="sm" @click="open(row.citekey)">Open paper</Button>
        <Button size="sm" variant="outline" @click="ask">Ask agent</Button>
        <Button size="sm" variant="outline" @click="copy">Copy citekey</Button>
      </div>
    </template>
  </div>
</template>
