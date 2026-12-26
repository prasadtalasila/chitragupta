<script setup lang="ts">
import { Ellipsis } from "lucide-vue-next";
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { draftUrl, reportAt } from "@/lib/draftUrls";
import IconButton from "@/shell/IconButton.vue";

// `reviews`: the draft's count of review reports, and `stale` of those older than the draft; null while the index is not known. `report`: the one report its links open, where it is one.
const props = defineProps<{ entry: DossierEntry; drifted: boolean; reviews: number | null; stale: number | null; report?: string; mode: "menu" | "sheet" }>();
const open = defineModel<boolean>("open", { default: false });
const title = computed(() => props.entry.title ?? props.entry.name);
const links = computed(() => ({ draft: draftUrl(props.entry.name), dossier: draftUrl(props.entry.name, "dossier"), reviews: reportAt(props.entry.name, props.report) }));
const none = computed(() => props.reviews === 0);
const staleNote = computed(() => (props.stale ? `${props.stale} of ${props.reviews} reports are older than the draft` : null));

const CHIP = "rounded-full border px-2 py-0.5 text-xs underline-offset-2 hover:underline";
const DRIFT = "border-amber-600 text-amber-800 dark:border-amber-400 dark:text-amber-300";
const CURRENT = "bg-kept text-kept-foreground rounded-full px-2 py-0.5 text-xs";
const ROW = "hover:bg-accent flex min-h-11 items-center justify-between gap-2 rounded-sm px-2 text-sm";
</script>

<template>
  <div v-if="mode === 'menu'" data-draft-actions class="ms-auto flex shrink-0 items-center gap-1" @click.stop @keydown.stop>
    <RouterLink v-if="drifted" data-drift-mark :to="links.dossier" title="The dossier no longer matches the corpus" :aria-label="`drift: the dossier of ${title}`" :class="[CHIP, DRIFT]">drift</RouterLink>
    <RouterLink v-if="staleNote" data-stale-mark :to="links.reviews" :title="staleNote" :aria-label="`${stale} stale: the reviews of ${title}`" :class="[CHIP, DRIFT]">{{ stale }} stale</RouterLink>
    <span v-else-if="reviews" data-stale-mark title="Every report is newer than the draft" :class="CURRENT">current</span>
    <Popover>
      <PopoverTrigger as-child>
        <IconButton :label="`More for ${title}`" class="size-7"><Ellipsis aria-hidden="true" /></IconButton>
      </PopoverTrigger>
      <PopoverContent align="end" class="w-56 p-1">
        <nav data-draft-menu :aria-label="`${title}: open`" class="flex flex-col">
          <RouterLink :to="links.draft" :class="ROW">Open the draft</RouterLink>
          <RouterLink :to="links.dossier" :class="ROW"><span>Open the dossier</span> <span v-if="drifted" :class="[CHIP, DRIFT]">drift</span></RouterLink>
          <span v-if="none" aria-disabled="true" :class="[ROW, 'text-muted-foreground']">No reviews</span>
          <RouterLink v-else :to="links.reviews" :class="ROW"><span>Open the checks</span> <span v-if="reviews !== null" class="text-muted-foreground text-xs">{{ reviews }}<template v-if="stale"> · {{ stale }} stale</template></span></RouterLink>
        </nav>
      </PopoverContent>
    </Popover>
  </div>
  <Sheet v-else v-model:open="open">
    <SheetContent side="bottom" class="gap-1 p-4">
      <SheetTitle>{{ title }}</SheetTitle>
      <SheetDescription class="font-mono text-xs">{{ entry.draft }}</SheetDescription>
      <nav data-draft-menu :aria-label="`${title}: open`" class="flex flex-col">
        <RouterLink :to="links.draft" :class="ROW">Open the draft</RouterLink>
        <RouterLink :to="links.dossier" :class="ROW"><span>Open the dossier</span> <span v-if="drifted" :class="[CHIP, DRIFT]">drift</span></RouterLink>
        <span v-if="none" aria-disabled="true" :class="[ROW, 'text-muted-foreground']">No reviews</span>
        <RouterLink v-else :to="links.reviews" :class="ROW"><span>Open the checks</span> <span v-if="reviews !== null" class="text-muted-foreground text-xs">{{ reviews }}<template v-if="stale"> · {{ stale }} stale</template></span></RouterLink>
      </nav>
    </SheetContent>
  </Sheet>
</template>
