<script setup lang="ts">
import { useElementSize, useEventListener } from "@vueuse/core";
import { computed, onBeforeUnmount, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { match, platformOf } from "@/keys/shortcuts";

import { type Group, groupRows, linesOf, type Placed } from "./groups";
import { CARD_KEYS } from "./keys";
import { useCardsState } from "./state";
import type { Anchor, CardRow, CardType, View } from "./types";

export interface Dot {
  line: number;
  tone: string;
}

const WIDE = 640;
const INLINE = 1440;
const GAP = 8;

const props = defineProps<{ view: View; types: CardType[]; anchor: (row: CardRow, type: CardType) => Anchor; revision: number; scroller: HTMLElement | null }>();
const emit = defineEmits<{ dots: [dots: Dot[], reopen: () => void] }>();
const state = useCardsState(props.view);
const root = ref<HTMLElement | null>(null);
const filtersOpen = ref(false);
// Rows toggled from their default: a lone row starts open, a row among others closed.
const toggled = ref(new Set<string>());
const tops = ref<Record<string, number>>({});
const scrollTop = ref(0);
const held = new Map<string, HTMLElement>();
const { width } = useElementSize(root, undefined, { box: "border-box" });
const wide = computed(() => width.value >= WIDE);
// Not vueuse's useWindowSize: every vueuse function the app uses ships in the initial bundle.
const windowWidth = ref(window.innerWidth);
useEventListener(window, "resize", () => (windowWidth.value = window.innerWidth));
const inline = computed(() => windowWidth.value >= INLINE);
const platform = platformOf(navigator);

const available = (type: CardType) => type.views.includes(props.view);
const on = (type: CardType) => available(type) && !state.off.includes(type.name);
const filterOf = (type: CardType) => type.filters.find((each) => each.key === state.filter[type.name]) ?? type.filters[0]!;
const shownOf = (type: CardType) => type.rows().filter((row) => filterOf(type).test(row));
const any = computed(() => props.types.some((type) => available(type) && type.rows().length > 0));
const count = computed(() => props.types.filter(on).reduce((sum, type) => sum + shownOf(type).length, 0));
const changedFilters = computed(() => props.types.filter((type) => on(type) && filterOf(type) !== type.filters[0]).length);
const placed = computed<Placed[]>(() => {
  void props.revision;
  return props.types.filter(on).flatMap((type) => shownOf(type).map((row) => ({ row, type, anchor: props.anchor(row, type) })));
});
const groups = computed(() => groupRows(placed.value));
const dots = computed<Dot[]>(() => {
  if (!state.hidden) return [];
  const lines = new Map<number, string>();
  for (const one of placed.value) if (one.row.line > 0 && !lines.has(one.row.line)) lines.set(one.row.line, one.type.tone);
  return [...lines].map(([line, tone]) => ({ line, tone }));
});

const isOpen = (group: Group, id: string) => (group.rows.length === 1) !== toggled.value.has(id);
const flip = (id: string) => {
  const next = new Set(toggled.value);
  if (!next.delete(id)) next.add(id);
  toggled.value = next;
};
function fold(group: Group): void {
  for (const one of group.rows) if (isOpen(group, one.row.id)) flip(one.row.id);
}
const toggleType = (type: CardType) => (state.off = on(type) ? [...state.off, type.name] : state.off.filter((name) => name !== type.name));
const reopen = () => (state.hidden = false);

watch(() => JSON.stringify(dots.value), () => emit("dots", dots.value, reopen));
useEventListener(
  window,
  "keydown",
  (event: KeyboardEvent) => {
    if (!any.value || !match(event, platform, CARD_KEYS)) return;
    event.preventDefault();
    state.hidden = !state.hidden;
  },
  { capture: true },
);

// Each card level with its words, pushed down below the card above when they would overlap.
function layout(): void {
  if (!wide.value || state.hidden) return;
  let floor = 0;
  const next: Record<string, number> = {};
  for (const group of groups.value) {
    const top = Math.max(group.top, floor);
    next[group.key] = top;
    floor = top + held.get(group.key)!.offsetHeight + GAP;
  }
  tops.value = next;
}
watch([groups, wide, () => state.hidden, toggled], layout, { flush: "post" });
// A card grows when a row opens or its detail changes; the cards below it move down.
const resized = window.ResizeObserver ? new ResizeObserver(() => layout()) : null;
onBeforeUnmount(() => resized?.disconnect());
useEventListener(() => props.scroller, "scroll", () => (scrollTop.value = props.scroller!.scrollTop));

function hold(key: string, element: unknown): void {
  if (!element) return void held.delete(key);
  held.set(key, element as HTMLElement);
  resized?.observe(element as HTMLElement);
}
</script>

<template>
  <div v-if="any && !(state.hidden && wide)" data-cards-head class="flex flex-wrap items-center gap-1 text-xs">
    <span class="me-1 font-semibold">Cards · {{ count }}</span>
    <template v-if="state.hidden">
      <span v-for="type in types.filter(on)" :key="type.name" data-count :title="type.name" class="rounded px-1 font-medium" :style="{ color: type.tone }">{{ shownOf(type).length }}</span>
    </template>
    <template v-else>
      <button
        v-for="type in types"
        :key="type.name"
        type="button"
        :data-type-chip="type.name"
        :aria-pressed="on(type)"
        :disabled="!available(type)"
        :class="['rounded-full border px-2 py-0.5', on(type) && 'bg-foreground text-background font-semibold', !available(type) && 'opacity-60']"
        @click="toggleType(type)"
      >
        {{ available(type) ? `${type.name} ${shownOf(type).length}` : `${type.name} · Edit view only` }}
      </button>
      <button v-if="!inline" type="button" data-cards-filters-toggle :aria-expanded="filtersOpen" class="rounded-md border px-2 py-0.5" @click="filtersOpen = !filtersOpen">
        Filters ▾{{ changedFilters ? ` (${changedFilters} on)` : "" }}
      </button>
    </template>
    <Button size="xs" variant="outline" class="ms-auto" data-cards-hide title="Alt+C" @click="state.hidden = !state.hidden">
      {{ state.hidden ? "▴ Open" : wide ? "Hide ▸" : "▾ Close" }}
    </Button>
  </div>
  <div v-if="any && !state.hidden && (inline || filtersOpen)" data-cards-filters class="flex flex-col gap-1 text-xs">
    <div v-for="type in types.filter(on)" :key="type.name" role="group" :aria-label="type.name" class="flex flex-wrap items-center gap-1">
      <span class="text-muted-foreground me-1 w-14">{{ type.name }}</span>
      <button
        v-for="filter in type.filters"
        :key="filter.key"
        type="button"
        :data-chip="filter.key"
        :aria-pressed="filterOf(type) === filter"
        :class="['rounded-full border px-2 py-0.5', filterOf(type) === filter && 'bg-accent font-semibold']"
        @click="state.filter[type.name] = filter.key"
      >
        {{ filter.label }} {{ type.rows().filter((row) => filter.test(row)).length }}
      </button>
    </div>
  </div>
  <div ref="root" :class="['flex min-h-64 flex-1', wide ? 'flex-row' : 'flex-col gap-2']">
    <slot />
    <button
      v-if="any && state.hidden && wide"
      type="button"
      data-cards-strip
      aria-label="Show the cards"
      class="bg-muted/40 flex w-[30px] shrink-0 flex-col items-center gap-2 border-l py-2 text-xs"
      @click="reopen"
    >
      <span>◂</span>
      <span class="[writing-mode:vertical-rl]">Cards · {{ count }}</span>
      <template v-for="type in types.filter(on)" :key="type.name">
        <span class="size-2 rounded-full" :style="{ background: type.tone }" />
        <span data-count :title="type.name">{{ shownOf(type).length }}</span>
      </template>
    </button>
    <div
      v-if="any && !state.hidden"
      data-cards
      :data-wide="wide || undefined"
      :class="wide ? 'bg-muted/40 relative w-80 shrink-0 overflow-hidden border-l' : 'max-h-48 min-h-0 overflow-y-auto'"
    >
      <ul aria-label="Cards" :class="wide ? 'absolute inset-x-0 top-0' : 'flex flex-col gap-2'" :style="wide ? { transform: `translateY(${-scrollTop}px)` } : undefined">
        <li
          v-for="group in groups"
          :key="group.key"
          :ref="(element) => hold(group.key, element)"
          data-card-group
          :class="['bg-background rounded-lg border p-2 text-xs shadow-xs', wide && 'absolute inset-x-2']"
          :style="wide ? { top: `${tops[group.key] ?? 0}px` } : undefined"
        >
          <div v-if="group.rows.length > 1" class="mb-1 flex items-center font-semibold">
            {{ linesOf(group) }} · {{ group.rows.length }}
            <button v-if="group.rows.some((one) => isOpen(group, one.row.id))" type="button" class="text-muted-foreground ms-auto font-normal" @click="fold(group)">fold ▴</button>
          </div>
          <ul class="flex flex-col divide-y">
            <li v-for="one in group.rows" :key="one.row.id" data-card-row class="py-1" v-bind="one.type.attrs(one.row)">
              <div class="flex flex-wrap items-center justify-end gap-1.5">
                <span class="rounded border px-1 text-[0.65rem] font-semibold uppercase" :style="{ color: one.type.tone }">{{ one.type.name }}</span>
                <button type="button" data-row-toggle :aria-expanded="isOpen(group, one.row.id)" class="flex min-w-40 flex-1 items-center gap-1.5 text-start" @click="flip(one.row.id)">
                  <component :is="one.type.summary" :row="one.row" />
                </button>
                <component :is="one.type.quick" v-if="!isOpen(group, one.row.id)" :row="one.row" @open="flip(one.row.id)" />
              </div>
              <div v-if="isOpen(group, one.row.id)" class="mt-1">
                <component :is="one.type.detail" :row="one.row" />
              </div>
            </li>
          </ul>
        </li>
      </ul>
    </div>
  </div>
</template>
