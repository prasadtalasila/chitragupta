<script setup lang="ts">
import { Ellipsis } from "lucide-vue-next";
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { draftUrl } from "@/lib/draftUrls";
import IconButton from "@/shell/IconButton.vue";

// `reviews`: the draft's count of review reports, and `stale` of those older than the draft; null while the index is not known.
const props = defineProps<{ entry: DossierEntry; drifted: boolean; reviews: number | null; stale: number | null; mode: "chips" | "menu" | "sheet" }>();
const open = defineModel<boolean>("open", { default: false });
const title = computed(() => props.entry.title ?? props.entry.name);
const links = computed(() => ({ draft: draftUrl(props.entry.name), dossier: draftUrl(props.entry.name, "dossier"), reviews: draftUrl(props.entry.name, "reviews") }));
const none = computed(() => props.reviews === 0);
const staleNote = computed(() => (props.stale ? `${props.stale} of ${props.reviews} reports are older than the draft` : null));
// Each chip's name starts with its words and names the draft, so the rows' chips are told apart.
const names = computed(() => ({
  draft: `Draft: ${title.value}`,
  dossier: `Dossier${props.drifted ? " · drift" : ""}: ${title.value}`,
  reviews: none.value ? `No reviews: ${title.value}` : `Reviews${props.reviews === null ? "" : ` · ${props.reviews}`}: ${title.value}`,
}));

const CHIP = "rounded-full border px-2 py-0.5 text-xs underline-offset-2 hover:underline";
const DRIFT = "border-amber-600 text-amber-800 dark:border-amber-400 dark:text-amber-300";
const CURRENT = "bg-kept text-kept-foreground rounded-full px-2 py-0.5 text-xs";
const ROW = "hover:bg-accent flex min-h-11 items-center justify-between gap-2 rounded-sm px-2 text-sm";
</script>

<template>
  <div v-if="mode === 'chips'" data-draft-actions class="ms-auto flex shrink-0 items-center gap-1" @click.stop @keydown.stop>
    <RouterLink :to="links.draft" :aria-label="names.draft" :class="CHIP">Draft</RouterLink>
    <RouterLink :to="links.dossier" :aria-label="names.dossier" :class="[CHIP, drifted && DRIFT]">Dossier<template v-if="drifted"> · drift</template></RouterLink>
    <span v-if="none" aria-disabled="true" :aria-label="names.reviews" :class="[CHIP, 'text-muted-foreground no-underline hover:no-underline']">No reviews</span>
    <RouterLink v-else :to="links.reviews" :aria-label="names.reviews" :class="CHIP">Reviews<template v-if="reviews !== null"> · {{ reviews }}</template></RouterLink>
    <span v-if="staleNote" data-stale-mark :title="staleNote" :class="[CHIP, DRIFT, 'no-underline hover:no-underline']">{{ stale }} stale</span>
    <span v-else-if="reviews" data-stale-mark title="Every report is newer than the draft" :class="CURRENT">current</span>
  </div>
  <div v-else-if="mode === 'menu'" data-draft-actions class="ms-auto shrink-0" @click.stop @keydown.stop>
    <Popover>
      <PopoverTrigger as-child>
        <IconButton :label="`More for ${title}`" class="size-7"><Ellipsis aria-hidden="true" /></IconButton>
      </PopoverTrigger>
      <PopoverContent align="end" class="w-56 p-1">
        <nav data-draft-menu :aria-label="`${title}: open`" class="flex flex-col">
          <RouterLink :to="links.draft" :class="ROW">Open the draft</RouterLink>
          <RouterLink :to="links.dossier" :class="ROW"><span>Open the dossier</span> <span v-if="drifted" :class="[CHIP, DRIFT]">drift</span></RouterLink>
          <span v-if="none" aria-disabled="true" :class="[ROW, 'text-muted-foreground']">No reviews</span>
          <RouterLink v-else :to="links.reviews" :class="ROW"><span>Open reviews</span> <span v-if="reviews !== null" class="text-muted-foreground text-xs">{{ reviews }}<template v-if="stale"> · {{ stale }} stale</template></span></RouterLink>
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
        <RouterLink v-else :to="links.reviews" :class="ROW"><span>Open reviews</span> <span v-if="reviews !== null" class="text-muted-foreground text-xs">{{ reviews }}<template v-if="stale"> · {{ stale }} stale</template></span></RouterLink>
      </nav>
    </SheetContent>
  </Sheet>
</template>
