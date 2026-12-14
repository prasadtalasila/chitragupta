<script setup lang="ts">
import { useElementSize, useEventListener } from "@vueuse/core";
import { computed, ref, watch } from "vue";

import { dismissStyle, restoreStyle } from "@/api/draftText";
import type { Dismissal } from "@/api/generated/draft/style";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { useConsoleStore } from "@/stores/console";

import type { Editor } from "./codemirror";
import type { Level, StyleFinding } from "./findings";

type Filter = "all" | Level | "dismissed";

const WIDE = 768;
const GAP = 8;
const TAGS: Record<Level, string> = {
  error: "bg-destructive/10 text-destructive",
  warning: "bg-rejected text-rejected-foreground",
  suggestion: "bg-kept text-kept-foreground",
};

// `revision` moves on every change to the text or the editor's geometry; the editor's own state is not reactive.
const props = defineProps<{ draft: string; findings: StyleFinding[]; editor: Editor | null; revision: number }>();
const root = ref<HTMLElement | null>(null);
const filter = ref<Filter>("all");
// Each lasts until the next style run, which replaces the findings.
const fixed = ref(new Set<string>());
const changed = ref(new Map<string, Dismissal | null>());
const dismissing = ref<string | null>(null);
const reason = ref("");
const busy = ref(false);
const problem = ref<{ id: string; text: string } | null>(null);
const tops = ref<Record<string, number>>({});
const scrollTop = ref(0);
const cards = new Map<string, HTMLElement>();
const { width } = useElementSize(root, undefined, { box: "border-box" });
const wide = computed(() => width.value >= WIDE);

const dismissalOf = (card: StyleFinding) => (changed.value.has(card.id) ? changed.value.get(card.id) : card.dismissed);
const live = computed(() => props.findings.filter((card) => !dismissalOf(card)));
const chips = computed(() => {
  const count = (level: Level) => live.value.filter((card) => card.level === level).length;
  return [
    { filter: "all" as const, label: "All", count: live.value.length },
    { filter: "error" as const, label: "Errors", count: count("error") },
    { filter: "warning" as const, label: "Warnings", count: count("warning") },
    { filter: "suggestion" as const, label: "Suggestions", count: count("suggestion") },
    { filter: "dismissed" as const, label: "Dismissed", count: props.findings.length - live.value.length },
  ];
});
const shown = computed(() => {
  void props.revision;
  const chosen =
    filter.value === "dismissed"
      ? props.findings.filter((card) => dismissalOf(card))
      : live.value.filter((card) => filter.value === "all" || card.level === filter.value);
  const at = new Map(chosen.map((card) => [card.id, props.editor!.place(card.id).from]));
  return [...chosen].sort((one, other) => at.get(one.id)! - at.get(other.id)!);
});
const readable = computed(() => {
  void props.revision;
  return new Set(shown.value.filter((card) => props.editor?.reads(card.id, card.match)).map((card) => card.id));
});

watch(
  () => props.findings,
  () => {
    fixed.value = new Set();
    changed.value = new Map();
    dismissing.value = null;
    problem.value = null;
  },
);

// Each card level with its words, pushed down below the card above when they would overlap.
function layout(): void {
  if (!wide.value) return;
  let floor = 0;
  const next: Record<string, number> = {};
  for (const card of shown.value) {
    const top = Math.max(props.editor!.place(card.id).top, floor);
    next[card.id] = top;
    floor = top + cards.get(card.id)!.offsetHeight + GAP;
  }
  tops.value = next;
}
watch([shown, wide, dismissing, problem, () => fixed.value.size], layout, { flush: "post" });
useEventListener(() => props.editor?.scroller, "scroll", () => (scrollTop.value = props.editor!.scroller.scrollTop));

function held(id: string, element: unknown): void {
  if (element) cards.set(id, element as HTMLElement);
  else cards.delete(id);
}

const short = (rule: string) => rule.split(".").pop();
const choices = (card: StyleFinding) => (card.fix!.kind === "remove" ? [null] : card.fix!.replacements!);
const fixSays = (card: StyleFinding, replacement: string | null) => (replacement === null ? `Delete “${card.match}”` : `Replace with “${replacement}”`);
const dismissalSays = (when: Dismissal) => `dismissed ${when.date}${when.reason ? `: ${when.reason}` : ""}`;

function fix(card: StyleFinding, replacement: string | null): void {
  props.editor!.applyFix(card.id, card.match, replacement);
  fixed.value = new Set(fixed.value).add(card.id);
}

function startDismiss(card: StyleFinding): void {
  dismissing.value = card.id;
  reason.value = "";
}

async function send(card: StyleFinding, verb: string, write: () => Promise<{ payload: object; dismissal: Dismissal | null }>): Promise<void> {
  busy.value = true;
  problem.value = null;
  try {
    const { payload, dismissal } = await write();
    useConsoleStore().payload(payload);
    changed.value = new Map(changed.value).set(card.id, dismissal);
    props.editor!.quiet(card.id, dismissal !== null);
    dismissing.value = null;
  } catch (error) {
    useConsoleStore().refused(verb, error);
    problem.value = { id: card.id, text: loadProblem(error, "list") ?? "The server is not answering." };
  } finally {
    busy.value = false;
  }
}

function dismiss(card: StyleFinding): Promise<void> {
  return send(card, "draft style dismiss", async () => {
    const payload = await dismissStyle(props.draft, card.id, reason.value.trim());
    return { payload, dismissal: { reason: payload.dismissed.reason, date: payload.dismissed.date } };
  });
}

function restore(card: StyleFinding): Promise<void> {
  return send(card, "draft style restore", async () => ({ payload: await restoreStyle(props.draft, card.id), dismissal: null }));
}
</script>

<template>
  <div v-if="findings.length" role="group" aria-label="Style" class="flex flex-wrap items-center gap-1 text-xs">
    <span class="me-1 font-semibold">Style</span>
    <button
      v-for="chip in chips"
      :key="chip.filter"
      type="button"
      :data-chip="chip.filter"
      :aria-pressed="filter === chip.filter"
      :class="['rounded-full border px-2 py-0.5', filter === chip.filter && 'bg-accent font-semibold']"
      @click="filter = chip.filter"
    >
      {{ chip.label }} {{ chip.count }}
    </button>
  </div>
  <div ref="root" :class="['flex min-h-64 flex-1', wide ? 'flex-row' : 'flex-col gap-2']">
    <slot />
    <div
      v-if="findings.length"
      data-style-cards
      :data-wide="wide || undefined"
      :class="wide ? 'bg-muted/40 relative w-80 shrink-0 overflow-hidden border-l' : 'max-h-48 min-h-0 overflow-y-auto'"
    >
      <ul aria-label="Style findings" :class="wide ? 'absolute inset-x-0 top-0' : 'flex flex-col gap-2'" :style="wide ? { transform: `translateY(${-scrollTop}px)` } : undefined">
        <li
          v-for="card in shown"
          :key="card.id"
          :ref="(element) => held(card.id, element)"
          :data-style-card="card.id"
          :data-fixed="fixed.has(card.id) || undefined"
          :class="['bg-background rounded-lg border p-2 text-xs shadow-xs', wide && 'absolute inset-x-2', fixed.has(card.id) && 'opacity-60']"
          :style="wide ? { top: `${tops[card.id] ?? 0}px` } : undefined"
        >
          <div class="mb-1 flex items-center gap-1.5">
            <span :class="['rounded px-1 font-medium', TAGS[card.level]]">{{ card.level }}</span>
            <span class="font-semibold">{{ short(card.rule) }}</span>
            <span class="text-muted-foreground ms-auto">line {{ card.line }}</span>
          </div>
          <p class="mb-1.5">{{ card.message }}</p>
          <p v-if="fixed.has(card.id)" class="text-muted-foreground">fixed, save to re-check</p>
          <template v-else-if="dismissalOf(card)">
            <p class="text-muted-foreground mb-1.5">{{ dismissalSays(dismissalOf(card)!) }}</p>
            <Button size="xs" variant="outline" :disabled="busy" @click="restore(card)">Restore</Button>
          </template>
          <template v-else-if="dismissing === card.id">
            <input v-model="reason" aria-label="Reason, optional" placeholder="Reason, optional" class="mb-1.5 w-full rounded-md border px-1.5 py-0.5" />
            <div class="flex flex-wrap items-center gap-1.5">
              <Button size="xs" :disabled="busy" @click="dismiss(card)">Dismiss</Button>
              <Button size="xs" variant="outline" @click="dismissing = null">Cancel</Button>
              <span class="text-muted-foreground">kept in dossier; returns if this sentence changes</span>
            </div>
          </template>
          <div v-else class="flex flex-wrap gap-1.5">
            <template v-if="card.fix">
              <Button v-for="choice in choices(card)" :key="String(choice)" size="xs" :disabled="!readable.has(card.id)" @click="fix(card, choice)">
                {{ fixSays(card, choice) }}
              </Button>
            </template>
            <Button v-if="!card.fix || !readable.has(card.id)" size="xs" :variant="card.fix ? 'outline' : 'default'" @click="editor!.select(card.id)">Edit here</Button>
            <Button size="xs" variant="outline" @click="startDismiss(card)">Dismiss here</Button>
          </div>
          <p v-if="problem?.id === card.id" role="alert" class="text-destructive mt-1">{{ problem.text }}</p>
        </li>
      </ul>
    </div>
  </div>
</template>
