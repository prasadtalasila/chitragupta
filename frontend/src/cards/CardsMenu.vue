<script setup lang="ts">
import { ref, useId } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import type { CardRows } from "./rows";
import TypeCapsule from "./TypeCapsule.vue";
import type { CardType } from "./types";

defineProps<{ types: CardType[]; rows: CardRows }>();
const open = ref(false);
const off = useId();
let target: string | null = null;

// A status dot opens the menu on its type's section, its capsule focused.
function openAt(name: string | null): void {
  target = name;
  open.value = true;
}

function opened(event: Event): void {
  if (target === null) return;
  event.preventDefault();
  const section = (event.target as HTMLElement).querySelector<HTMLElement>(`[data-menu-section="${target}"]`)!;
  // A frame later: the menu has no height of its own to scroll in until it is placed.
  requestAnimationFrame(() => section.scrollIntoView?.({ block: "nearest" }));
  section.querySelector<HTMLElement>("[data-type-chip]")!.focus();
  target = null;
}

// A Run's question is a dialog of its own, which the menu would sit over.
function clicked(event: MouseEvent): void {
  if ((event.target as Element).closest("[data-run]")) open.value = false;
}

defineExpose({ openAt });
</script>

<template>
  <Popover v-model:open="open">
    <PopoverTrigger as-child>
      <Button size="xs" variant="outline" data-cards-filters-toggle @click="target = null">
        Filters ▾{{ rows.changedFilters.value ? ` (${rows.changedFilters.value} on)` : "" }}
      </Button>
    </PopoverTrigger>
    <PopoverContent
      data-cards-menu
      align="end"
      :collision-padding="16"
      class="flex max-h-[min(70vh,var(--reka-popover-content-available-height))] w-[min(34rem,calc(100vw-2rem))] flex-col gap-2 overflow-y-auto p-3 text-xs"
      @open-auto-focus="opened"
      @click="clicked"
    >
      <p class="text-sm font-semibold">Filters and reports</p>
      <section v-for="type in types" :key="type.name" :data-menu-section="type.name" role="group" :aria-label="type.name" class="flex flex-col gap-1 border-b pb-2">
        <div class="flex flex-wrap items-center gap-1">
          <TypeCapsule :type="type" :rows="rows" :said="`${off}-${type.name}`" />
          <button
            v-for="filter in type.filters"
            :key="filter.key"
            type="button"
            :data-chip="filter.key"
            :aria-pressed="rows.pressed(type, filter)"
            :disabled="!rows.on(type)"
            :class="['rounded-full border px-2 py-0.5', rows.pressed(type, filter) && 'bg-accent font-semibold', !rows.on(type) && 'opacity-50']"
            @click="rows.pick(type, filter)"
          >
            {{ rows.capsule(type, filter) }}
          </button>
        </div>
        <p v-if="!rows.available(type)" :id="`${off}-${type.name}`" class="text-muted-foreground">{{ rows.only(type) }}</p>
        <div :inert="!rows.on(type) || undefined" :class="!rows.on(type) && 'text-muted-foreground opacity-60'">
          <component :is="type.report" v-if="type.report" />
          <p v-else-if="rows.available(type)">{{ type.note }}</p>
        </div>
      </section>
      <p class="text-muted-foreground">A type's capsule turns it on or off, here or in the header. Off greys its filters and report.</p>
    </PopoverContent>
  </Popover>
</template>
