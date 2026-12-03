<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed } from "vue";

import {
  Combobox,
  ComboboxAnchor,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
  ComboboxViewport,
} from "@/components/ui/combobox";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useCorpusStore } from "@/stores/corpus";
import { useSearchStore } from "@/stores/search";

// A slug path never holds a space, so this cannot name a collection.
const ALL = "all collections";

const corpus = useCorpusStore();
const search = useSearchStore();
const none = computed(() => corpus.collections?.length === 0);
const chosen = computed({
  get: () => corpus.collection ?? ALL,
  set: (slug: string) => {
    void corpus.setCollection(slug === ALL ? null : slug);
    search.refresh();
  },
});

function displayOf(slug: string): string {
  return corpus.collections?.find((entry) => entry.slug === slug)?.display ?? (slug === ALL ? "" : slug);
}

function opened(open: boolean): void {
  if (open) void corpus.loadCollections();
}
</script>

<!-- The value sent is the slug; the core resolves it, and refuses one that names no collection. -->
<template>
  <div class="flex min-w-0 items-center gap-1 text-xs">
    <span id="corpus-collection-label">Collection</span>
    <UnavailableButton v-if="none" :why="corpus.noCollections" aria-labelledby="corpus-collection-label corpus-collection-none">
      <span id="corpus-collection-none">All collections</span>
    </UnavailableButton>
    <Combobox v-else v-model="chosen" @update:open="opened">
      <ComboboxAnchor class="relative w-48 min-w-0">
        <ComboboxInput
          aria-labelledby="corpus-collection-label"
          placeholder="All collections"
          class="pr-8"
          :display-value="displayOf"
        />
        <ComboboxTrigger aria-label="Show the collections" class="absolute inset-y-0 right-0 flex items-center px-2">
          <ChevronDown class="size-4" aria-hidden="true" />
        </ComboboxTrigger>
      </ComboboxAnchor>
      <ComboboxList align="start" class="w-64">
        <ComboboxViewport class="p-1">
          <ComboboxEmpty>No collection matches.</ComboboxEmpty>
          <ComboboxItem :value="ALL" text-value="All collections">All collections</ComboboxItem>
          <ComboboxItem
            v-for="entry in corpus.collections ?? []"
            :key="entry.slug"
            :value="entry.slug"
            :text-value="entry.display"
          >
            <span class="min-w-0 flex-1 truncate">{{ entry.display }}</span> <span class="text-xs">{{ entry.papers }}</span>
          </ComboboxItem>
        </ComboboxViewport>
      </ComboboxList>
    </Combobox>
  </div>
</template>
