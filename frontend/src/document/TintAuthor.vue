<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { ref } from "vue";

import { Popover, PopoverContent } from "@/components/ui/popover";
import { useShellWidth } from "@/composables/useShellWidth";

import { EDIT_HERE } from "./chosenBlock";

const props = defineProps<{ tinted: HTMLElement }>();
const emit = defineEmits<{ close: [] }>();

// More than this popover's height: a button this near above the words could be under it.
const REACH = 96;

// Asked for once more after a redraw has taken the words out of the page.
const reader = props.tinted.closest<HTMLElement>("[data-read]")!;
useShellWidth(ref(reader), (width) => width === 0 && emit("close"));

// The part of its box in view. Edit here comes with the same tap: near the words, the two are one anchor, which the
// popover stands clear of on whichever side it has room.
const anchor = {
  getBoundingClientRect() {
    const words = props.tinted.getBoundingClientRect();
    const pane = reader.getBoundingClientRect();
    const button = document.querySelector(EDIT_HERE)?.getBoundingClientRect();
    let top = Math.max(words.top, pane.top);
    let bottom = Math.min(words.bottom, pane.bottom);
    if (button && button.bottom > top - REACH) {
      top = Math.min(top, button.top);
      bottom = Math.max(bottom, button.bottom);
    }
    return new DOMRect(words.x, top, words.width, bottom - top);
  },
};

useEventListener(
  document,
  "pointerdown",
  (event: PointerEvent) => {
    if (!(event.target as Element).closest("[data-tint-author]")) emit("close");
  },
  { capture: true },
);
// On the way down, so an Esc that closes this does not also clear the paragraph's mark.
useEventListener(
  document,
  "keydown",
  (event: KeyboardEvent) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
    }
    emit("close");
  },
  { capture: true },
);
</script>

<template>
  <!-- Placed again on each frame: the button comes, and a heading's words move, after the tap. -->
  <Popover :open="true">
    <PopoverContent
      data-tint-author
      aria-label="Who wrote this"
      :reference="anchor"
      :collision-padding="8"
      update-position-strategy="always"
      prioritize-position
      class="w-max max-w-[min(20rem,calc(100vw-1rem))] px-3 py-2 text-sm"
      @open-auto-focus.prevent
    >
      <p class="break-words">{{ tinted.title }}</p>
    </PopoverContent>
  </Popover>
</template>
