<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";

import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import { headings, type Picked, sectionAt } from "./where";

// Drawn beside the Read pane, never inside it: the pane's blocks are patched in from rendered HTML, which would drop
// or fight a node added there, and a button in each heading would add a tab stop to its one-block navigation.
const props = defineProps<{ root: HTMLElement; sections: readonly SectionEntry[]; blocked: string | null; moveBlocked: string | null; chip: number | null; narrow: boolean; chosen: number | null }>();
const emit = defineEmits<{ carry: [picked: Picked, move: boolean] }>();
const hovered = ref<number | null>(null);
const focused = ref<number | null>(null);
const tick = ref(0);
const menu = ref(false);
const trigger = ref<InstanceType<typeof Button> | null>(null);

const titles = computed(() => headings(props.sections));

function blocks(): HTMLElement[] {
  return [...props.root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
}

// A heading that opens the draft is its title, and carrying it would carry the whole draft.
function headingLine(target: EventTarget | null): number | null {
  let block = target as HTMLElement | null;
  while (block && block.parentElement !== props.root) block = block.parentElement;
  if (!block?.dataset.line || !/^H[1-6]$/.test(block.tagName)) return null;
  if (block.tagName === "H1" && block === blocks()[0]) return null;
  return Number(block.dataset.line);
}

function blockAt(line: number): HTMLElement | undefined {
  return blocks().find((block) => Number(block.dataset.line) >= line);
}

function chosenBlock(): HTMLElement | null {
  return blocks().findLast((block) => props.chosen !== null && Number(block.dataset.line) <= props.chosen) ?? null;
}

function topOf(block: HTMLElement): number {
  return block.getBoundingClientRect().top - props.root.parentElement!.getBoundingClientRect().top;
}

function firstShown(): number | null {
  const top = props.root.getBoundingClientRect().top;
  const shown = blocks().find((block) => headingLine(block) !== null && block.getBoundingClientRect().bottom > top);
  return shown ? Number(shown.dataset.line) : null;
}

const line = computed(() => {
  void tick.value;
  // The narrow tier's tall buttons would overlap: only the chosen block has its own.
  if (props.narrow && props.chosen !== null) return headingLine(chosenBlock());
  return focused.value ?? hovered.value ?? (props.narrow ? firstShown() : null);
});
// Read only once a block is placed, so there is a line.
const title = computed(() => titles.value.get(line.value!) ?? null);
const place = computed(() => {
  void tick.value;
  const block = line.value === null ? undefined : blockAt(line.value);
  return block ? { top: `${topOf(block)}px` } : null;
});
const chipPlace = computed(() => {
  void tick.value;
  const block = props.chip === null ? undefined : blockAt(props.chip);
  // Edit here stands where the chip does.
  return block && block !== chosenBlock() ? { top: `${topOf(block)}px` } : null;
});

const onOver = (event: Event) => (hovered.value = headingLine(event.target) ?? hovered.value);
const onFocus = (event: Event) => (focused.value = headingLine(event.target));
const onScroll = () => tick.value++;

// The button is the next Tab stop after its focused heading, ahead of the citations in the blocks below it.
function onTab(event: KeyboardEvent): void {
  if (event.key !== "Tab" || event.shiftKey || headingLine(event.target) === null || !trigger.value) return;
  event.preventDefault();
  (trigger.value.$el as HTMLElement).focus();
}

function back(event: KeyboardEvent): void {
  if (event.key !== "Tab" || !event.shiftKey || focused.value === null) return;
  event.preventDefault();
  blockAt(focused.value)!.focus();
}
watch(() => props.sections, onScroll, { flush: "post" });

const LISTENERS = [
  ["mouseover", onOver],
  ["click", onOver],
  ["focusin", onFocus],
  ["scroll", onScroll],
  ["keydown", onTab],
] as const;

const sized = new ResizeObserver(onScroll);

watch(
  () => props.root,
  (root, old) => {
    if (old) sized.unobserve(old);
    sized.observe(root);
    for (const [name, handler] of LISTENERS) {
      old?.removeEventListener(name, handler as (event: Event) => void);
      root.addEventListener(name, handler as (event: Event) => void);
    }
  },
  { immediate: true },
);
onBeforeUnmount(() => {
  sized.disconnect();
  for (const [name, handler] of LISTENERS) props.root.removeEventListener(name, handler as (event: Event) => void);
});

function choose(move: boolean): void {
  menu.value = false;
  emit("carry", sectionAt(props.sections, line.value!)!, move);
}
</script>

<template>
  <div v-if="place && title" data-heading-carry class="absolute right-3" :style="place">
    <Popover v-model:open="menu">
      <PopoverTrigger as-child>
        <Button ref="trigger" size="sm" variant="outline" class="h-7 px-2" :aria-label="`Carry the section “${title}”`" @keydown="back">⋯</Button>
      </PopoverTrigger>
      <PopoverContent align="end" class="flex w-64 flex-col gap-1 p-1" data-heading-menu>
        <Button variant="ghost" size="sm" class="justify-start" data-carry-copy :disabled="blocked !== null" @click="choose(false)">Copy section to another draft…</Button>
        <Button variant="ghost" size="sm" class="justify-start" data-carry-move :disabled="(blocked ?? moveBlocked) !== null" @click="choose(true)">Move section to another draft…</Button>
        <p v-if="blocked ?? moveBlocked" class="text-muted-foreground px-2 pb-1 text-xs">{{ blocked ?? `Move: ${moveBlocked}` }}</p>
      </PopoverContent>
    </Popover>
  </div>
  <span v-if="chipPlace" data-carried-chip role="note" class="bg-muted pointer-events-none absolute right-14 rounded-full border px-2 text-xs" :style="chipPlace">carried</span>
</template>
