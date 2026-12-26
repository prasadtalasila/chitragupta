<script setup lang="ts">
import { ChevronDown, ChevronUp } from "lucide-vue-next";
import { useResizeObserver } from "@vueuse/core";
import { computed, nextTick, onMounted, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { CONSOLE_MIN, useLayoutStore } from "@/stores/layout";
import { useConsoleStore } from "@/stores/console";

const STEP = 16;

const layout = useLayoutStore();
const store = useConsoleStore();
const log = ref<HTMLElement | null>(null);
const root = ref<HTMLElement | null>(null);
const column = ref<HTMLElement | null>(null);
const copied = ref("");
const narrow = computed(() => layout.tier === "narrow");
const open = computed(() => layout.consoleShown);
const lastLine = computed(() => {
  const last = store.last;
  if (last === null) return "Nothing has run yet.";
  return last.command === null ? last.title! : `$ ${last.command}`;
});

watch(
  () => [store.entries.length, store.last?.text, open.value],
  () => (log.value!.scrollTop = log.value!.scrollHeight),
  { flush: "post" },
);

watch(
  () => store.revealed,
  async (id) => {
    if (id === null) return;
    store.revealed = null;
    // The log is unhidden after this watcher runs, and a hidden entry takes no focus.
    await nextTick();
    const entry = log.value!.querySelector<HTMLElement>(`[data-entry="${id}"]`);
    entry?.scrollIntoView({ block: "nearest" });
    entry?.focus({ preventScroll: true });
  },
);

onMounted(() => (column.value = root.value!.closest<HTMLElement>("[data-work-column]")));
useResizeObserver(column, ([entry]) => (layout.columnHeight = entry!.contentRect.height));

function toggle(): void {
  layout.setConsoleOpen(!open.value);
}

watch(open, (opened) => {
  if (opened) store.unread = false;
});

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(store.copy());
    copied.value = "Copied the console.";
  } catch {
    copied.value = "The browser did not allow the copy.";
  }
}

function onKeydown(event: KeyboardEvent): void {
  const by = { ArrowUp: STEP, ArrowDown: -STEP }[event.key];
  if (by === undefined) return;
  event.preventDefault();
  layout.setConsoleHeight(layout.consoleShownHeight + by);
}

function onPointerdown(event: PointerEvent): void {
  const startY = event.clientY;
  const startHeight = layout.consoleShownHeight;
  const move = (moved: PointerEvent) => layout.setConsoleHeight(startHeight + startY - moved.clientY);
  const up = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}
</script>

<template>
  <section ref="root" aria-label="Console" data-console class="bg-background flex shrink-0 flex-col border-t">
    <div
      v-if="open && !narrow"
      role="separator"
      tabindex="0"
      aria-orientation="horizontal"
      aria-label="Resize the console"
      :aria-valuenow="layout.consoleShownHeight"
      :aria-valuemin="CONSOLE_MIN"
      :aria-valuemax="Number.isFinite(layout.consoleMax) ? layout.consoleMax : undefined"
      data-console-handle
      class="bg-border focus-visible:ring-ring h-px cursor-row-resize focus-visible:ring-1 focus-visible:outline-hidden"
      @keydown="onKeydown"
      @pointerdown="onPointerdown"
    />
    <div class="flex min-h-7 shrink-0 items-center gap-2 px-2 text-xs">
      <Button variant="ghost" size="xs" :aria-expanded="open" aria-controls="console-log" data-console-toggle @click="toggle">
        <ChevronDown v-if="open" aria-hidden="true" /><ChevronUp v-else aria-hidden="true" />Console
        <span v-if="store.unread && !open" data-console-unread class="bg-primary size-1.5 rounded-full"><span class="sr-only">, new output</span></span>
      </Button>
      <span data-console-last class="text-muted-foreground min-w-0 flex-1 truncate font-mono">{{ open ? "" : lastLine }}</span>
      <template v-if="open">
        <Button variant="ghost" size="xs" :disabled="!store.entries.length" @click="copy">Copy</Button>
        <Button variant="ghost" size="xs" :disabled="!store.entries.length" @click="store.clear()">Clear</Button>
      </template>
      <span aria-live="polite" class="sr-only">{{ copied }}</span>
    </div>
    <div
      v-show="open"
      id="console-log"
      ref="log"
      role="log"
      aria-label="Console output"
      aria-relevant="additions"
      tabindex="0"
      data-console-log
      :class="['overflow-y-auto px-3 pb-2 font-mono text-xs', narrow && 'max-h-[40vh]']"
      :style="narrow ? undefined : { height: `${layout.consoleShownHeight}px` }"
    >
      <p v-if="!store.entries.length" class="text-muted-foreground">Nothing has run yet.</p>
      <article v-for="entry in store.entries" tabindex="-1" :key="entry.id" :data-entry="entry.id" class="border-b py-1 last:border-b-0" :data-failed="entry.failed || undefined">
        <p class="font-semibold">
          <span v-if="entry.failed" class="sr-only">Failed: </span>
          <template v-if="entry.command !== null">$ {{ entry.command }}</template>
          <template v-else>{{ entry.title }}</template>
          <time class="text-muted-foreground ms-2 font-normal" :datetime="new Date(entry.time).toISOString()">{{ new Date(entry.time).toLocaleTimeString() }}</time>
        </p>
        <pre :class="['break-words whitespace-pre-wrap', entry.failed && 'text-destructive']">{{ entry.text }}</pre>
        <p v-if="entry.ended">{{ entry.ended }}</p>
      </article>
    </div>
  </section>
</template>
