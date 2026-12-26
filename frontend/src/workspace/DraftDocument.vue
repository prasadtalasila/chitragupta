<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, ref, watch } from "vue";

import { getDossierFile } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import type { GatePayload } from "@/api/generated/draft/gate";
import { loadProblem } from "@/api/problems";
import type { AskEditor } from "@/cards/rewrite/asks";
import type { Claim } from "@/cards/types";
import ReadOverlay from "@/carry/ReadOverlay.vue";
import SelectionBar from "@/carry/SelectionBar.vue";
import { useCarry } from "@/carry/useCarry";
import { useRewritePart } from "@/carry/useRewritePart";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useShellWidth } from "@/composables/useShellWidth";
import { useChosenBlock } from "@/document/chosenBlock";
import EditHere from "@/document/EditHere.vue";
import type { Focus } from "@/document/focus";
import { bufferKey, buffers } from "@/editor/buffers";
import { tintOf } from "@/document/tint";
import { PAPER_MIN } from "@/layout/tiers";
import { OUTLINE_MD } from "@/outline/folds";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import CitationSteps from "./CitationSteps.vue";
import type { Mode } from "./modes";
import ResultLine from "./ResultLine.vue";
import { type Scrolling, useFollow } from "./useFollow";
import { useResult } from "./useResult";

// Loaded on the first Read and the first Edit: markdown-it, KaTeX and CodeMirror stay out of the initial JS.
const MarkdownRead = defineAsyncComponent(() => import("@/document/MarkdownRead.vue"));
const TexRead = defineAsyncComponent(() => import("@/document/TexRead.vue"));
const DraftEditor = defineAsyncComponent(() => import("@/editor/DraftEditor.vue"));
// The Source cards beside Read view's text load with it, from the editor's chunk.
const ReadCards = defineAsyncComponent(() => import("@/cards/ReadCards.vue"));
const CarryDialog = defineAsyncComponent(() => import("@/carry/CarryDialog.vue"));
// Shown only after a carry: it and its Undo stay out of the initial JS.
const CarryBanner = defineAsyncComponent(() => import("@/carry/CarryBanner.vue"));

type ReaderApi = Scrolling & {
  citedLines(key: string): number[];
  target(line: number | null, key: string, moveFocus?: boolean): void;
  el?(): HTMLElement;
  topAt(line: number): number;
  scroller(): HTMLElement;
};
type EditorApi = Scrolling & AskEditor & { goto(line: number): void; drop(): Promise<void>; selected(): { first: number; last: number } | null; cursorLine(): number | null };

// `name`: one of the dossier's own files; none is the draft. `readOnly`: a file the pipeline writes, never edited. `skeleton`: the draft holds points.
const props = defineProps<{ draft: string; name?: string | null; mode: Mode; readOnly?: boolean; focus?: Focus | null; skeleton?: boolean }>();
const emit = defineEmits<{ mode: [mode: Mode]; saved: [gate: GatePayload | null]; dirty: [dirty: boolean] }>();
const layout = useLayoutStore();
const steps = useStepsStore();
const root = ref<HTMLElement | null>(null);
const editor = ref<EditorApi | null>(null);
const reader = ref<ReaderApi | null>(null);
const width = ref(Infinity);
const text = ref<string | null>(null);
// The fingerprint of the text on disk that Read view shows, which its Source cards must have been read from.
const expect = ref("");
const problem = ref<string | null>(null);
// Unsaved text kept from an editor taken down is still unsaved, though none shows it yet.
const dirty = ref(buffers.has(bufferKey(props.draft, props.name)));
const opened = ref(props.mode !== "read");
const tab = ref<"edit" | "read">("edit");

const file = computed(() => props.name ?? props.draft);
const tex = computed(() => file.value.endsWith(".tex"));
// The core's gate, as the steps report it: read when the draft opens, after each save, gate and sync.
const unknown = computed(() => (props.name ? [] : (steps.drafts[props.draft]?.entry?.gate?.unknown.map((found) => found.citekey) ?? [])));
const result = useResult(() => props.draft, () => Boolean(props.name), expect, ({ line, citekey }) => (editShown.value ? editAt(line) : reader.value?.target(line, citekey)));
if (!props.name && !steps.drafts[props.draft]) void steps.refresh(props.draft);
const tinted = computed(() => tintOf(props.draft));
// The ranges name the text they were read from; once it changes they would tint the wrong words.
watch(text, (now, before) => {
  if (before !== null && now !== before) tinted.value.on = false;
});
// Two halves of the pane's minimum each, or tabs.
const fits = computed(() => width.value >= 2 * PAPER_MIN);
const tabbed = computed(() => props.mode === "split" && (!fits.value || layout.tier !== "wide"));
const editShown = computed(() => props.mode === "edit" || (props.mode === "split" && (!tabbed.value || tab.value === "edit")));
const readShown = computed(() => props.mode === "read" || (props.mode === "split" && (!tabbed.value || tab.value === "read")));
const sideBySide = computed(() => props.mode === "split" && !tabbed.value);
const carryable = computed(() => !props.name && !tex.value);
const carry = useCarry({ draft: () => props.draft, text, dirty, carryable, reader, editor, editShown, readShown });
const rewrite = useRewritePart(() => opened.value && !props.readOnly && !props.name, () => carry.editLines.value !== null);
const barLines = computed(() => (editShown.value && rewrite.settled.value && (!tex.value || rewrite.part.value) ? carry.editLines.value : null));

// The pane's own width, padding and all: the halves split the pane, as two panes would.
const measured = computed(() => root.value?.closest<HTMLElement>("[data-pane]") ?? root.value);
useShellWidth(measured, (found) => (width.value = found));

// Only the latest answer is shown. `again`: Read's text is shown and only being refreshed, so a failure keeps it,
// and the next cards that say it is out of date ask again.
let asked = 0;
let reloadedFor: string | null = null;
async function load(again = false): Promise<void> {
  const mine = ++asked;
  if (!again) problem.value = null;
  try {
    const found = props.name ? await getDossierFile(props.draft, props.name) : await getDraftText(props.draft);
    if (mine !== asked) return;
    text.value = found.text;
    expect.value = found.expect;
  } catch (error) {
    if (mine !== asked) return;
    if (again) reloadedFor = null;
    else problem.value = loadProblem(error, "list") ?? "The server is not answering.";
  }
}

watch(file, () => load(), { immediate: true });

const cited = ref<number[] | null>(null);
const at = ref(0);
const landed = watch(reader, async (found) => {
  if (!found || !props.focus) return;
  landed();
  await nextTick();
  const { line, key } = props.focus;
  if (props.name) return found.target(line, key);
  cited.value = found.citedLines(key);
  at.value = startAt(cited.value, line);
  found.target(line ?? cited.value[0] ?? null, key);
});

// The link's line starts the citing paragraph: TeX's cited lines hold the \cite, at or after it; Markdown's are the
// blocks' own lines, at or before it.
function startAt(lines: number[], line: number | null): number {
  if (line === null) return 0;
  if (!tex.value) return Math.max(0, lines.findLastIndex((candidate) => candidate <= line));
  const next = lines.findIndex((candidate) => candidate >= line);
  return next === -1 ? lines.length - 1 : next;
}

function stepTo(index: number): void {
  at.value = index;
  reader.value!.target(cited.value![index]!, props.focus!.key, false);
}
watch(
  () => props.mode,
  (mode) => (opened.value ||= mode !== "read"),
);

function saved(next: string, gate: GatePayload | null, fingerprint: string): void {
  text.value = next;
  expect.value = fingerprint;
  carry.saved();
  emit("saved", gate);
}

// The editor loads on its first Edit, and a hidden one takes no focus and no scroll: the line waits for it.
const wanted = ref<number | null>(null);
watch([editor, wanted, editShown], async ([found, line, shown]) => {
  if (!found || line === null || !shown) return;
  wanted.value = null;
  await nextTick();
  found.goto(line);
});

function editAt(line: number): void {
  if (props.readOnly) return;
  if (props.mode === "read") emit("mode", "edit");
  tab.value = "edit";
  opened.value = true;
  wanted.value = line;
}

// No use in a file that is never edited, nor beside the editor.
const offered = computed(() => !props.readOnly && readShown.value && !editShown.value);
const chosen = useChosenBlock(reader, offered, [file, text], editAt);

// A finger has no last place in the editor to go back to by hand: Edit opens where it was reading.
function editInView(event: MouseEvent): void {
  if (offered.value && ["touch", "pen"].includes((event as PointerEvent).pointerType)) wanted.value = reader.value?.topLine() ?? null;
}

// Read view's Rephrase: Edit view selects the card's sentence once it is shown and its cards are placed.
const claim = ref<Claim | null>(null);
function rephrase(asked: Claim): void {
  claim.value = asked;
  if (props.mode === "read") emit("mode", "edit");
  tab.value = "edit";
  opened.value = true;
}

// The editor read the file on disk again: Read shows what it read.
function reread(next: string, fingerprint: string): void {
  text.value = next;
  expect.value = fingerprint;
}

// The cards were read from a newer file than Read shows: it is read again, once for each such file.
function outdated(fingerprint: string): void {
  if (fingerprint === reloadedFor) return;
  reloadedFor = fingerprint;
  void load(true);
}

// From the editor's text, Tab goes to the bar over it, past the cards that come first in the page.
function toBar(event: KeyboardEvent): void {
  if (event.shiftKey || !(event.target as Element).closest(".cm-content")) return;
  const first = root.value!.querySelector<HTMLElement>("[data-selection-bar] button:enabled");
  if (!first) return;
  event.preventDefault();
  first.focus();
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === "Tab") toBar(event);
  if (event.key === "Escape" && props.mode === "edit" && !dirty.value) emit("mode", "read");
}

const follow = useFollow(sideBySide);

defineExpose({ fits, reload: () => load(), editAt, editInView, drop: () => editor.value?.drop(), fingerprint: () => editor.value?.fingerprint() || expect.value });
</script>

<template>
  <div ref="root" class="flex h-full min-h-0 flex-col gap-2">
    <slot name="toolbar" :fits="fits" :dirty="dirty" :expect="expect" :edit-in-view="editInView" :carry="carryable && text !== null ? carry.here : null" :carry-blocked="carry.blocked.value" />
    <ResultLine :outcome="result.outcome.value" :gate="result.gate.value" @show="result.show" @command="result.command" />
    <p v-if="carry.note.value" data-carry-note role="status" class="text-muted-foreground text-sm">{{ carry.note.value }}</p>
    <CarryBanner v-if="carry.result.value && !name" :result="carry.result.value" :blocked="carry.blocked.value" @undone="load()" @changes="carry.changes" />
    <CitationSteps v-if="focus && cited" :citekey="focus.key" :lines="cited" :at="at" @step="stepTo" />
    <Tabs v-if="tabbed" v-model="tab" class="shrink-0">
      <TabsList aria-label="Side by side">
        <TabsTrigger value="edit">Edit</TabsTrigger>
        <TabsTrigger value="read">Read</TabsTrigger>
      </TabsList>
    </Tabs>
    <div :class="['relative grid min-h-0 flex-1 gap-2', sideBySide ? 'grid-cols-2' : 'grid-cols-1']" data-document :data-mode="mode" @pointerdown.capture="chosen.began" @mousedown.capture="chosen.swallow" @click.capture="chosen.swallow">
      <div v-if="opened && !readOnly" v-show="editShown" data-edit-side class="flex min-h-0 flex-col" @keydown="onKeydown">
        <DraftEditor
          ref="editor"
          :draft="draft"
          :name="name"
          :claim="editShown ? claim : null"
          @claimed="claim = null"
          @reread="reread"
          :shown="editShown"
          :skeleton="skeleton"
          @saved="saved"
          @dirty="(dirty = $event), emit('dirty', $event)"
          @scrolled="follow(editor, reader)"
          @selected="carry.editLines.value = editor!.selected()"
        />
      </div>
      <div v-show="readShown" data-read-side class="relative min-h-0 overflow-hidden rounded-md border">
        <p v-if="problem" role="status" class="p-3 text-sm">{{ problem }}</p>
        <p v-else-if="text === null" role="status" class="p-3 text-sm">Loading the text…</p>
        <ReadCards v-else :draft="draft" :expect="expect" :reader="reader" :enabled="!name" @rephrase="rephrase" @outdated="outdated">
          <div data-read-text class="relative grid min-h-40 min-w-0 flex-1 grid-cols-1 grid-rows-1" @keydown.capture="chosen.tab">
            <TexRead v-if="tex" ref="reader" :text="text" :unknown="unknown" :marked="focus?.key" :chosen="chosen.line.value" @chosen="chosen.choose" @edit="editAt" @scrolled="follow(reader, editor)" />
            <MarkdownRead
              v-else
              ref="reader"
              :draft="draft"
              :text="text"
              :unknown="unknown"
              :marked="focus?.key"
              :tint="!name && tinted.on ? tinted.ranges : undefined"
              :shown="tinted.shown"
              :outline="name === OUTLINE_MD"
              :chosen="chosen.line.value"
              @chosen="chosen.choose"
              @edit="editAt"
              @scrolled="follow(reader, editor)"
            />
            <EditHere v-if="chosen.line.value !== null" :line="chosen.line.value" v-bind="chosen.place.value" @edit="chosen.edit" @back="chosen.back" />
            <ReadOverlay v-if="carryable && carry.root.value" :root="carry.root.value" :sections="carry.sections.value" :blocked="carry.blocked.value" :move-blocked="carry.moveBlocked.value" :chip="carry.chipLine.value" :narrow="layout.tier === 'narrow'" :chosen="chosen.line.value" @carry="carry.carry" />
          </div>
        </ReadCards>
      </div>
      <SelectionBar
        v-if="!name && text !== null"
        :alone="tex"
        :root="carry.root.value"
        :text="text"
        :edit-lines="barLines"
        :pick-edit="() => editor?.selected() ?? null"
        :blocked="carry.blocked.value"
        :move-blocked="carry.moveBlocked.value"
        :narrow="layout.tier === 'narrow'"
        @carry="carry.carry"
        @leave="editor!.focus()"
        :rewrites="rewrite.part.value !== null"
      >
        <component :is="rewrite.part.value" v-if="rewrite.part.value && editor && barLines" :draft="draft" :editor="editor" :lines="barLines" />
      </SelectionBar>
    </div>
    <CarryDialog v-if="carry.asked.value" :key="carry.asked.value.id" v-model:open="carry.open.value" :source="draft" :picked="carry.asked.value.picked" :move="carry.asked.value.move" :move-blocked="carry.moveBlocked.value" @done="carry.done" />
  </div>
</template>
