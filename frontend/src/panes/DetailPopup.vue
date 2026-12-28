<script setup lang="ts">
import { X } from "lucide-vue-next";
import { computed, nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { isSearchBox } from "@/search/focus";
import { isTextEntry } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";

import { POPUP } from "./popup";
import { usePresses } from "./presses";

// `choice` tells one choice from another; `label` only names it, and two may share a name. The popup is not modal to the page:
// only the view behind it, in the default slot, is inert, and what stays usable is drawn outside this component.
// `reading`: the paper in the `paper` slot, which covers the view while the details wait, hidden, in theirs.
const props = defineProps<{ open: boolean; label: string; choice: string; reading?: string | null }>();
const emit = defineEmits<{ close: []; back: [] }>();

const layout = useLayoutStore();
const presses = usePresses();
const view = ref<HTMLElement | null>(null);
const popup = ref<HTMLElement | null>(null);
const body = ref<HTMLElement | null>(null);
const sheet = ref<HTMLElement | null>(null);
let opener: HTMLElement | null = null;
let readFrom: HTMLElement | null = null;
let scrolled = 0;
const last = ref<HTMLElement | null>(null);
provide(POPUP, computed(() => (props.reading ? null : popup.value)));

// Where the keys scroll what is shown.
function rest(): void {
  (sheet.value?.querySelector<HTMLElement>("[data-reader-heading]") ?? sheet.value ?? body.value)?.focus({ preventScroll: true });
}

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
  void nextTick(rest);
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
    if (now) return opened();
    // A press on something in it may have closed it.
    presses.turned();
    if (holdsFocus()) void nextTick(giveBack);
  },
);
watch(
  () => props.choice,
  () => {
    readFrom = null;
    scrolled = 0;
    if (!props.open || body.value === null) return;
    presses.turned();
    body.value.scrollTop = 0;
    if (holdsFocus()) rest();
  },
  { flush: "post" },
);
// Read before the update hides the details, which not every browser keeps at their place.
watch(
  () => props.reading,
  (_, before) => {
    if (!before && body.value !== null) scrolled = body.value.scrollTop;
  },
);
watch(
  () => props.reading,
  (now, before) => {
    if (!now && body.value !== null) body.value.scrollTop = scrolled;
    if (!before) readFrom = last.value;
    if (!props.open || !holdsFocus()) return;
    // The rest of the press that changed what is shown is not for what it brought under the pointer.
    presses.turned();
    if (!now && readFrom?.isConnected) readFrom.focus({ preventScroll: true });
    else rest();
  },
  { flush: "post" },
);

// A control that goes or is disabled takes the focus with it, and Esc and the scrolling keys would reach nothing. The
// reader's heading comes after its sheet, which holds the focus for it.
const changes = new MutationObserver(() => {
  const had = last.value;
  const left = had !== null && (!popup.value!.contains(had) || had.matches(":disabled"));
  if ((left && holdsFocus()) || (sheet.value !== null && document.activeElement === sheet.value)) rest();
});
watch(popup, (now) => (now ? changes.observe(now, { childList: true, subtree: true, attributeFilter: ["disabled"] }) : changes.disconnect()), { flush: "post" });
onBeforeUnmount(() => changes.disconnect());

// The focus is gone from a control that still stands: the person took it elsewhere, and no change brings it back.
async function focusLeft(): Promise<void> {
  await Promise.resolve();
  const had = last.value;
  if (had?.isConnected && !had.matches(":disabled") && !popup.value?.contains(document.activeElement)) last.value = null;
}

function escaped(event: KeyboardEvent): void {
  // The page's own Esc took it, to clear the marked words.
  if (event.defaultPrevented) return;
  presses.over();
  if (props.reading) emit("back");
  else emit("close");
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
    <div ref="view" data-popup-view tabindex="-1" :inert="open || undefined" class="isolate flex h-full min-h-0 flex-col overflow-y-auto px-3 pb-3">
      <slot />
    </div>
    <template v-if="open">
      <div data-popup-scrim aria-hidden="true" class="absolute inset-0" @mousedown.prevent="rest" @click="close" />
      <section
        ref="popup"
        role="dialog"
        tabindex="-1"
        :aria-label="label"
        data-detail-popup
        :data-reading="reading || undefined"
        :class="['bg-background absolute flex flex-col', reading ? 'inset-0' : 'rounded-md border shadow-lg', !reading && (layout.tier === 'wide' ? 'inset-y-2 right-2 h-fit max-h-[calc(100%-1rem)] w-96 max-w-[calc(100%-1rem)]' : 'inset-x-2 bottom-2 max-h-1/2')]"
        @focus="rest"
        @focusout="focusLeft"
        @focusin="last = $event.target as HTMLElement"
        @keydown.esc.stop="escaped"
      >
        <div :class="reading ? 'absolute top-0 right-0 z-10' : 'flex shrink-0 items-start gap-2 ps-3'">
          <h2 :class="reading ? 'sr-only' : 'min-w-0 flex-1 py-2.5 text-base leading-6 font-semibold break-words'">{{ label }}</h2>
          <Button variant="ghost" size="icon" class="size-11 shrink-0" aria-label="Close" @click="close"><X aria-hidden="true" /></Button>
        </div>
        <div ref="body" data-popup-body tabindex="0" :hidden="Boolean(reading)" class="mx-1 mb-1 min-h-0 overflow-y-auto overscroll-contain px-2 pt-1 pb-2">
          <slot name="details" />
        </div>
        <div v-if="reading" ref="sheet" tabindex="-1" class="flex min-h-0 flex-1 flex-col px-3 pt-1 pb-2" @focus="rest"><slot name="paper" /></div>
      </section>
    </template>
  </div>
</template>
