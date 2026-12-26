<script setup lang="ts">
import { X } from "lucide-vue-next";
import { nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { isSearchBox } from "@/search/focus";
import { isTextEntry } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";

import { POPUP } from "./popup";
import { usePresses } from "./presses";

// `choice` tells one choice from another; `label` only names it, and two may share a name. The popup is not modal to the page:
// only the view behind it, in the default slot, is inert, and what stays usable is drawn outside this component.
const props = defineProps<{ open: boolean; label: string; choice: string }>();
const emit = defineEmits<{ close: [] }>();

const layout = useLayoutStore();
const presses = usePresses();
const view = ref<HTMLElement | null>(null);
const popup = ref<HTMLElement | null>(null);
const body = ref<HTMLElement | null>(null);
let opener: HTMLElement | null = null;
const last = ref<HTMLElement | null>(null);
provide(POPUP, popup);

function holdsFocus(): boolean {
  const active = document.activeElement;
  return active === null || active === document.body || Boolean(popup.value?.contains(active));
}

function opened(): void {
  presses.opened();
  const active = document.activeElement as HTMLElement | null;
  opener = active === document.body ? null : active;
  // Opened by a link's answer, not by the person, it never takes the focus out of a box being typed in elsewhere.
  if (isSearchBox(active) || (isTextEntry(active) && !view.value!.closest("[data-pane]")?.contains(active))) return;
  void nextTick(() => body.value?.focus({ preventScroll: true }));
}

function giveBack(): void {
  opener?.focus({ preventScroll: true });
  if (opener !== null && document.activeElement === opener) return;
  (view.value!.querySelector<HTMLElement>("[data-view-focus]") ?? view.value!).focus({ preventScroll: true });
}

onMounted(() => props.open && opened());
// Before the update, while the view can still hold the focus and the popup is still there.
watch(
  () => props.open,
  (now) => {
    if (now) opened();
    else if (holdsFocus()) void nextTick(giveBack);
  },
);
watch(
  () => props.choice,
  () => {
    if (!props.open || body.value === null) return;
    body.value.scrollTop = 0;
    if (holdsFocus()) body.value.focus({ preventScroll: true });
  },
  { flush: "post" },
);

// A control that goes or is disabled takes the focus with it, and Esc and the scrolling keys would reach nothing.
const changes = new MutationObserver(() => {
  const had = last.value;
  const left = had !== null && (!popup.value!.contains(had) || had.matches(":disabled"));
  if (left && holdsFocus()) body.value!.focus({ preventScroll: true });
});
watch(popup, (now) => (now ? changes.observe(now, { childList: true, subtree: true, attributeFilter: ["disabled"] }) : changes.disconnect()), { flush: "post" });
onBeforeUnmount(() => changes.disconnect());

// The focus is gone from a control that still stands: the person took it elsewhere, and no change brings it back.
async function focusLeft(): Promise<void> {
  await Promise.resolve();
  const had = last.value;
  if (had?.isConnected && !had.matches(":disabled") && !popup.value?.contains(document.activeElement)) last.value = null;
}

function escaped(): void {
  presses.over();
  emit("close");
}

function close(): void {
  presses.closed();
  emit("close");
}
</script>

<template>
  <!-- The margins undo the pane body's padding, so the view scrolls to the pane's edges. -->
  <div
    class="relative -mx-3 -mb-3 min-h-0 flex-1"
    @pointerdown.capture="presses.began"
    @mousedown.capture="presses.swallow"
    @touchstart.capture="presses.swallow"
    @pointerup.capture="presses.swallow"
    @click.capture="presses.swallow"
  >
    <div ref="view" data-popup-view tabindex="-1" :inert="open || undefined" class="flex h-full min-h-0 flex-col overflow-y-auto px-3 pb-3">
      <slot />
    </div>
    <template v-if="open">
      <div data-popup-scrim aria-hidden="true" class="absolute inset-0" @mousedown.prevent="body!.focus({ preventScroll: true })" @click="close" />
      <section
        ref="popup"
        role="dialog"
        tabindex="-1"
        :aria-label="label"
        data-detail-popup
        :class="['bg-background absolute flex flex-col rounded-md border shadow-lg', layout.tier === 'wide' ? 'inset-y-2 right-2 h-fit max-h-[calc(100%-1rem)] w-96 max-w-[calc(100%-1rem)]' : 'inset-x-2 bottom-2 max-h-1/2']"
        @focus="body!.focus({ preventScroll: true })"
        @focusout="focusLeft"
        @focusin="last = $event.target as HTMLElement"
        @keydown.esc.stop="escaped"
      >
        <div class="flex shrink-0 items-start gap-2 ps-3">
          <h2 class="min-w-0 flex-1 py-2.5 text-base leading-6 font-semibold break-words">{{ label }}</h2>
          <Button variant="ghost" size="icon" class="size-11 shrink-0" aria-label="Close" @click="close"><X aria-hidden="true" /></Button>
        </div>
        <div ref="body" data-popup-body tabindex="0" class="mx-1 mb-1 min-h-0 overflow-y-auto overscroll-contain px-2 pt-1 pb-2">
          <slot name="details" />
        </div>
      </section>
    </template>
  </div>
</template>
