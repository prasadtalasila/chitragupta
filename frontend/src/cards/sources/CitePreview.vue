<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent } from "@/components/ui/popover";

import type { PreviewHost } from "./citeHost";

// Not modal: the popover would keep Tab going round inside it, so its Tab is stopped before that. Drawn beside the card panel, never in it, so it works with the cards hidden.
const props = defineProps<{ host: PreviewHost }>();
const shown = computed(() => props.host.shown);
// Asked for once more after the preview has closed.
const anchor = computed(() => {
  const { rect } = shown.value!;
  return { getBoundingClientRect: () => rect };
});

// A finger lifted has not left: the next one put down elsewhere has.
function left(event: PointerEvent): void {
  if (event.pointerType !== "touch") props.host.exit("pointer");
}
useEventListener(
  document,
  "pointerdown",
  (event: PointerEvent) => {
    if (!(event.target as Element).closest("[data-cite-preview]")) props.host.exit("pointer");
  },
  { capture: true },
);
</script>

<template>
  <Popover v-if="shown" :open="true">
    <PopoverContent
      data-cite-preview
      align="start"
      :reference="anchor"
      :collision-padding="8"
      :aria-label="`Evidence for ${shown.citekey}`"
      class="w-max max-w-[min(25rem,calc(100vw-1rem))] p-3 text-sm"
      @open-auto-focus.prevent
      @mousedown.prevent
      @pointerenter="host.enter('pointer')"
      @pointerleave="left"
      @focusin="host.enter('focus', $event.relatedTarget)"
      @focusout="host.exit('focus')"
    >
      <div class="flex flex-col gap-1.5" @keydown.tab.stop>
        <div :id="shown.id" class="flex flex-col gap-1.5">
          <p data-preview-title class="font-semibold">{{ shown.title }}</p>
          <p v-if="shown.facts" data-preview-facts class="text-muted-foreground text-xs">{{ shown.facts }}</p>
          <blockquote v-if="shown.quoted" data-preview-says class="border-primary/50 line-clamp-3 border-s-2 ps-2 italic">{{ shown.says }}</blockquote>
          <p v-else data-preview-says>{{ shown.says }}</p>
        </div>
        <div v-if="shown.opens" class="flex items-center gap-2">
          <Button size="xs" @click="shown.open()">Open paper</Button>
          <span v-if="!shown.touch" data-preview-hint class="text-muted-foreground text-xs">{{ shown.read ? "Shift+click · Enter" : "Shift+click" }}</span>
        </div>
      </div>
    </PopoverContent>
  </Popover>
</template>
