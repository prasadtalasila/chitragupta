<script setup lang="ts">
import { useElementSize, useEventListener } from "@vueuse/core";
import { computed, nextTick, ref, watch } from "vue";

import { Button } from "@/components/ui/button";

import { linesOf } from "./groups";
import { CHORD, isCardsKey } from "./chord";
import { useCardLayout } from "./layout";
import { useOpenRows } from "./open";
import { type Dot, useCardRows } from "./rows";
import { useCardsState } from "./state";
import type { Anchor, CardRow, CardType, View } from "./types";

const WIDE = 640;
const INLINE = 1440;

const props = defineProps<{ view: View; types: CardType[]; anchor: (row: CardRow, type: CardType) => Anchor; revision: number; scroller: HTMLElement | null }>();
const emit = defineEmits<{ dots: [dots: Dot[], reopen: () => void]; hidden: [hidden: boolean] }>();
const state = useCardsState(props.view);
const root = ref<HTMLElement | null>(null);
const head = ref<HTMLElement | null>(null);
const strip = ref<HTMLElement | null>(null);
const list = ref<HTMLElement | null>(null);
const filtersOpen = ref(false);
const { width } = useElementSize(root, undefined, { box: "border-box" });
const wide = computed(() => width.value >= WIDE);
// Not vueuse's useWindowSize: every vueuse function the app uses ships in the initial bundle.
const windowWidth = ref(window.innerWidth);
useEventListener(window, "resize", () => (windowWidth.value = window.innerWidth));
const inline = computed(() => windowWidth.value >= INLINE);
const { available, on, pressed, counted, label, any, shown, count, changedFilters, groups, dots, pick, toggleType } = useCardRows(props, state);
const { chosen, isOpen, flip, fold } = useOpenRows(groups);
const { tops, scrollTop, layout } = useCardLayout(groups, list, () => wide.value && !state.hidden, () => props.scroller);
const counts = computed(() => shown.value.map((type) => `${type.name} ${counted(type)}`).join(", "));
const reopen = () => (state.hidden = false);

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
  <div v-if="any && !(state.hidden && wide)" ref="head" data-cards-head class="flex flex-wrap items-center gap-1 text-xs">
    <span class="me-1 font-semibold">Cards · {{ count }}</span>
    <template v-if="state.hidden">
      <span v-for="type in shown" :key="type.name" data-count :title="type.name" class="rounded px-1 font-medium" :style="{ color: type.tone }">{{ counted(type) }}</span>
    </template>
    <template v-else>
      <button
        v-for="type in types"
        :key="type.name"
        type="button"
        :data-type-chip="type.name"
        :aria-pressed="on(type)"
        :disabled="!available(type)"
        :class="['rounded-full border px-2 py-0.5', type.none?.() ? 'border-dashed opacity-60' : on(type) && 'bg-foreground text-background font-semibold', !available(type) && 'opacity-60']"
        @click="toggleType(type)"
      >
        {{ label(type) }}
      </button>
      <button v-if="!inline" type="button" data-cards-filters-toggle :aria-expanded="filtersOpen" class="rounded-md border px-2 py-0.5" @click="filtersOpen = !filtersOpen">
        Filters ▾{{ changedFilters ? ` (${changedFilters} on)` : "" }}
      </button>
    </template>
    <Button
      size="xs"
      variant="outline"
      class="ms-auto"
      data-cards-hide
      :title="`${state.hidden ? 'Show' : 'Hide'} the cards (${CHORD})`"
      aria-keyshortcuts="Control+Shift+7"
      @click="state.hidden = !state.hidden"
    >
      {{ state.hidden ? "▴ Open" : wide ? "Hide ▸" : "▾ Close" }}
    </Button>
  </div>
  <div v-if="any && !state.hidden && (inline || filtersOpen)" data-cards-filters class="flex flex-col gap-1 text-xs">
    <div v-for="type in shown" :key="type.name" role="group" :aria-label="type.name" class="flex flex-wrap items-center gap-1">
      <span class="text-muted-foreground me-1 w-14">{{ type.name }}</span>
      <button
        v-for="filter in type.filters"
        :key="filter.key"
        type="button"
        :data-chip="filter.key"
        :aria-pressed="pressed(type, filter)"
        :class="['rounded-full border px-2 py-0.5', pressed(type, filter) && 'bg-accent font-semibold']"
        @click="pick(type, filter)"
      >
        {{ filter.label }} {{ type.rows().filter((row) => filter.test(row) && !row.quiet).length }}
      </button>
    </div>
  </div>
  <template v-if="any && !state.hidden">
    <template v-for="type in shown" :key="type.name">
      <component :is="type.header" v-if="type.header" />
    </template>
  </template>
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
    <div
      v-if="any && !state.hidden"
      data-cards
      :data-wide="wide || undefined"
      :class="wide ? 'bg-muted/40 relative w-80 shrink-0 overflow-hidden border-l' : 'max-h-48 min-h-0 overflow-y-auto'"
    >
      <ul ref="list" aria-label="Cards" :class="wide ? 'absolute inset-x-0 top-0' : 'flex flex-col gap-2'" :style="wide ? { transform: `translateY(${-scrollTop}px)` } : undefined">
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
            <li v-for="one in group.rows" :key="one.key" data-card-row class="py-1" v-bind="one.type.attrs(one.row)">
              <div class="flex flex-wrap items-center justify-end gap-1.5">
                <span class="rounded border px-1 text-[0.65rem] font-semibold uppercase" :style="{ color: one.type.tone }">{{ one.type.name }}</span>
                <button type="button" data-row-toggle :aria-expanded="isOpen(group, one.key)" class="flex min-w-40 flex-1 items-center gap-1.5 text-start" @click="flip(group, one.key)">
                  <component :is="one.type.summary" :row="one.row" />
                </button>
                <component :is="one.type.quick" v-if="!isOpen(group, one.key)" :row="one.row" @open="flip(group, one.key)" />
              </div>
              <div v-if="isOpen(group, one.key)" class="mt-1">
                <component :is="one.type.detail" :row="one.row" />
              </div>
            </li>
          </ul>
        </li>
      </ul>
    </div>
  </div>
</template>
