<script setup lang="ts">
import { useElementSize, useEventListener } from "@vueuse/core";
import { X } from "lucide-vue-next";
import { computed, nextTick, provide, ref, useId, watch } from "vue";

import { Button } from "@/components/ui/button";

import { linesOf } from "./groups";
import { CHORD, isCardsKey } from "./chord";
import CardsHandle from "./CardsHandle.vue";
import CardsMenu from "./CardsMenu.vue";
import { BACK_TO_FILTERS } from "./focus";
import { useCardLayout } from "./layout";
import { useOpenRows } from "./open";
import { type Dot, useCardRows } from "./rows";
import { useCardsState } from "./state";
import TypeCapsule from "./TypeCapsule.vue";
import type { Anchor, CardRow, CardType, Status, View } from "./types";
import { fittedWidth } from "./width";

const WIDE = 640;
const DOTS: Record<Status["state"], string> = { ok: "bg-status-ok", stale: "bg-status-warn", busy: "bg-status-warn", none: "bg-muted-foreground" };

const props = defineProps<{ draft: string; view: View; types: CardType[]; anchor: (row: CardRow, type: CardType) => Anchor; revision: number; scroller: HTMLElement | null }>();
const emit = defineEmits<{ dots: [dots: Dot[], reopen: () => void]; hidden: [hidden: boolean] }>();
const state = useCardsState(props.view);
const column = useId();
const off = useId();
const root = ref<HTMLElement | null>(null);
const head = ref<HTMLElement | null>(null);
const strip = ref<HTMLElement | null>(null);
const list = ref<HTMLElement | null>(null);
const menu = ref<InstanceType<typeof CardsMenu> | null>(null);
const { width } = useElementSize(root, undefined, { box: "border-box" });
const { height: headHeight } = useElementSize(head, undefined, { box: "border-box" });
const wide = computed(() => width.value >= WIDE);
// Closed under the text, as on a phone, a second row of them is taken from the text.
const capsules = computed(() => (state.hidden && !wide.value ? props.types.filter((type) => !type.unused?.()) : props.types));
const shownWidth = computed(() => fittedWidth(state.width, width.value));
const rows = useCardRows(props, state);
const { counted, any, missing, shown, count, statuses, groups, dots } = rows;
const { chosen, isOpen, asked, flip, fold } = useOpenRows(groups);
const { tops, shift, layout } = useCardLayout(groups, list, () => wide.value && !state.hidden, () => props.scroller, () => headHeight.value);
const counts = computed(() => shown.value.map((type) => `${type.name} ${counted(type)}`).join(", "));
const hiddenRows = rows.hidden.count;

const toggles = () => [...list.value!.querySelectorAll<HTMLElement>("[data-row-toggle]")];

// The button pressed goes with its row: the focus moves to the row that takes its place, or to what brings them back.
async function hide(type: CardType, row: CardRow, event: MouseEvent): Promise<void> {
  const at = toggles().indexOf((event.currentTarget as Element).closest("[data-card-row]")!.querySelector("[data-row-toggle]")!);
  rows.hidden.hide(type, row.id);
  await nextTick();
  const left = toggles();
  (left[Math.min(at, left.length - 1)] ?? head.value!.querySelector<HTMLElement>("[data-hidden-rows] button")!).focus();
}

async function showAll(): Promise<void> {
  const before = new Set(toggles().map((found) => found.dataset.rowToggle));
  rows.hidden.showAll();
  await nextTick();
  (toggles().find((found) => !before.has(found.dataset.rowToggle)) ?? head.value!.querySelector<HTMLElement>("[data-cards-hide]")!).focus();
}

const reopen = () => (state.hidden = false);
provide(BACK_TO_FILTERS, (event: Event) => {
  event.preventDefault();
  head.value?.querySelector<HTMLElement>("[data-cards-filters-toggle]")?.focus();
});

watch(chosen, layout, { flush: "post" });
watch(() => state.hidden, (hidden) => emit("hidden", hidden), { immediate: true });
watch(() => JSON.stringify(dots.value), () => emit("dots", dots.value, reopen));
// Whatever hid or showed the cards, focus lands on what brings them back or hides them again.
watch(
  () => state.hidden,
  async (hidden) => {
    await nextTick();
    (hidden && wide.value ? strip.value : head.value?.querySelector<HTMLElement>("[data-cards-hide]"))?.focus();
  },
);
const SIDES = "[data-edit-side], [data-read-side]";
const displayed = (element: HTMLElement | null): boolean => !element || (element.style.display !== "none" && displayed(element.parentElement));
// The chord is for the cards in view: Edit's and Read's side by side are told apart by where focus is, Edit's when
// it is in neither. Never while a dialog is open, which would lose the panel it was opened from.
function aimed(): boolean {
  if (document.querySelector('[role="dialog"][data-state="open"]') || !displayed(root.value)) return false;
  const mine = root.value!.closest<HTMLElement>(SIDES);
  const focused = document.activeElement?.closest(SIDES);
  if (!mine || focused) return !mine || focused === mine;
  const edit = mine.parentElement!.querySelector<HTMLElement>(":scope > [data-edit-side]");
  return mine === edit || !edit || !displayed(edit);
}
useEventListener(
  window,
  "keydown",
  (event: KeyboardEvent) => {
    if (!any.value || !isCardsKey(event) || !aimed()) return;
    event.preventDefault();
    state.hidden = !state.hidden;
  },
  { capture: true },
);
</script>

<template>
  <div ref="root" :class="['flex min-h-64 flex-1', wide ? 'flex-row' : 'flex-col gap-2']">
    <slot />
    <button
      v-if="any && state.hidden && wide"
      ref="strip"
      type="button"
      data-cards-strip
      aria-keyshortcuts="Control+Shift+7"
      class="bg-muted/40 flex w-[30px] shrink-0 flex-col items-center gap-2 border-l py-2 text-xs"
      @click="reopen"
    >
      <span>◂</span>
      <span class="[writing-mode:vertical-rl]">Cards · {{ count }}</span>
      <template v-for="type in shown" :key="type.name">
        <span class="size-2 rounded-full" :style="{ background: type.tone }" />
        <span data-count :title="type.name">{{ counted(type) }}</span>
      </template>
      <span class="sr-only">, show the cards: {{ counts }}</span>
    </button>
    <CardsHandle v-if="any && wide && !state.hidden" :aria-controls="column" :view="view" :shown="shownWidth" :total="width" @resize="state.width = $event" @hide="state.hidden = true" />
    <div
      v-if="any && !(state.hidden && wide)"
      :id="column"
      data-cards
      :data-wide="wide || undefined"
      :class="['bg-muted/40 flex min-h-0 flex-col', wide ? 'shrink-0 border-l' : 'rounded-md border']"
      :style="wide ? { width: `${shownWidth}px` } : undefined"
    >
      <div ref="head" data-cards-head class="flex flex-col gap-1.5 border-b p-2 text-xs">
        <div class="flex items-center gap-1">
          <span class="me-auto font-semibold">Cards · {{ count }}</span>
          <CardsMenu ref="menu" :types="types" :rows="rows" />
          <Button size="xs" variant="outline" data-cards-hide :title="`${state.hidden ? 'Show' : 'Hide'} the cards (${CHORD})`" aria-keyshortcuts="Control+Shift+7" @click="state.hidden = !state.hidden">
            {{ state.hidden ? "▴ Open" : wide ? "Hide ▸" : "▾ Close" }}
          </Button>
        </div>
        <div class="flex flex-wrap gap-1">
          <TypeCapsule v-for="type in capsules" :key="type.name" :type="type" :rows="rows" :said="off" />
        </div>
        <p v-if="missing" :id="off" data-types-off class="text-muted-foreground text-xs">{{ missing }}</p>
        <template v-if="!state.hidden">
          <div v-if="statuses.length" data-cards-status class="text-muted-foreground flex flex-wrap items-center gap-x-1">
            <span v-for="({ type, status }, index) in statuses" :key="type.name" class="inline-flex items-center gap-1">
              <span v-if="index" aria-hidden="true">·</span>
              <button
                type="button"
                :data-status-dot="type.name"
                :data-state="status.state"
                aria-haspopup="dialog"
                :aria-label="`${status.text}: open the ${type.name} filters and report`"
                class="inline-flex items-center gap-1 text-start"
                @click="menu!.openAt(type.name)"
              >
                <span aria-hidden="true" :class="['size-2 shrink-0 rounded-full', DOTS[status.state]]" />{{ status.text }}
              </button>
            </span>
          </div>
          <p v-if="hiddenRows" data-hidden-rows class="text-muted-foreground">{{ hiddenRows }} hidden until you reload · <button type="button" class="underline underline-offset-2" @click="showAll">Show</button></p>
          <template v-for="type in shown" :key="type.name">
            <component :is="type.messages" v-if="type.messages" />
          </template>
        </template>
      </div>
      <div v-if="!state.hidden" :class="wide ? 'relative min-h-0 flex-1 overflow-hidden' : 'max-h-[50vh] min-h-0 overflow-y-auto p-2'">
        <ul ref="list" aria-label="Cards" :class="wide ? 'absolute inset-x-0 top-0' : 'flex flex-col gap-2'" :style="wide ? { transform: `translateY(${-shift}px)` } : undefined">
          <li
            v-for="group in groups"
            :key="group.key"
            :data-group-key="group.key"
            data-card-group
            :aria-label="linesOf(group)"
            :class="['bg-background rounded-lg border p-2 text-xs shadow-xs', wide && 'absolute inset-x-2']"
            :style="wide ? { top: `${tops[group.key] ?? 0}px` } : undefined"
          >
            <div v-if="group.rows.length > 1 || group.title" class="mb-1 flex items-center font-semibold">
              {{ linesOf(group) }}
              <button v-if="group.rows.some((one) => isOpen(group, one.key))" type="button" class="text-muted-foreground ms-auto font-normal" @click="fold(group)">fold ▴</button>
            </div>
            <ul class="flex flex-col divide-y">
              <li v-for="one in group.rows" :key="one.key" data-card-row class="py-1" :class="one.row.settled && 'text-muted-foreground'" v-bind="one.type.attrs(one.row)">
                <div class="flex flex-wrap items-center justify-end gap-1.5">
                  <span class="rounded border px-1 text-[0.65rem] font-semibold uppercase" :style="one.row.settled ? undefined : { color: one.type.tone }">{{ one.type.name }}</span>
                  <button type="button" :data-row-toggle="one.key" :aria-expanded="isOpen(group, one.key)" class="flex min-w-40 flex-1 items-center gap-1.5 text-start" @click="flip(group, one.key)">
                    <template v-if="one.row.settled">
                      <span :data-settled="one.row.settled" class="line-clamp-2 wrap-anywhere">{{ one.row.settled }}</span>{{ " " }}
                      <span class="ms-auto shrink-0">line {{ one.row.line }}</span>
                    </template>
                    <component :is="one.type.summary" v-else :row="one.row" />
                  </button>
                  <component :is="one.type.quick" v-if="(!one.row.settled || one.row.answered) && !isOpen(group, one.key)" :row="one.row" @open="flip(group, one.key)" />
                  <Button v-if="one.row.hide !== undefined && !one.row.settled" size="icon-xs" variant="ghost" aria-label="Hide for now" title="Hide for now: it comes back when you reload, or press Show" @click="hide(one.type, one.row, $event)"><X aria-hidden="true" /></Button>
                </div>
                <div v-if="isOpen(group, one.key)" class="mt-1">
                  <component :is="one.type.detail" :row="one.row" v-bind="one.type.asks ? { asked: asked(group, one.key) } : {}" />
                </div>
              </li>
            </ul>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
