<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, ref, watch } from "vue";

import type { GatePayload } from "@/api/generated/draft/gate";
import type { AskEditor } from "@/cards/rewrite/asks";
import type { Claim } from "@/cards/types";
import ReadOverlay from "@/carry/ReadOverlay.vue";
import SelectionBar from "@/carry/SelectionBar.vue";
import ReadingLine from "@/cards/reader/ReadingLine.vue";
import { useCarry } from "@/carry/useCarry";
import { useRewritePart } from "@/carry/useRewritePart";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useShellWidth } from "@/composables/useShellWidth";
import { useChosenBlock } from "@/document/chosenBlock";
import EditHere from "@/document/EditHere.vue";
import { type Focus, startAt } from "@/document/focus";
import { EVIDENCE_MD } from "@/dossier/descriptions";
import { bufferKey, buffers } from "@/editor/buffers";
import { onKept, unsavedFiles } from "@/editor/unsaved";
import { tintOf } from "@/document/tint";
import { PAPER_MIN } from "@/layout/tiers";
import { OUTLINE_MD } from "@/outline/folds";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import CitationSteps from "./CitationSteps.vue";
import { useHold } from "./hold";
import type { Mode } from "./modes";
import ResultLine from "./ResultLine.vue";
import { type Scrolling, useFollow } from "./useFollow";
import { useResult } from "./useResult";
import { useShownText } from "./useShownText";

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
type EditorApi = Scrolling & AskEditor & { goto(line: number): void; drop(): Promise<void>; moved(): Promise<boolean>; fingerprint(): string; selected(): { first: number; last: number } | null; cursorLine(): number | null };

// `quietGate`: the next line already says that citations are missing.
// `name`: one of the dossier's own files; none is the draft. `readOnly`: a file the pipeline writes, never edited. `skeleton`: the draft holds points.
const props = defineProps<{ draft: string; name?: string | null; mode: Mode; readOnly?: boolean; focus?: Focus | null; skeleton?: boolean; quietGate?: boolean }>();
const emit = defineEmits<{ mode: [mode: Mode]; saved: [gate: GatePayload | null]; dirty: [dirty: boolean]; changed: [] }>();
const layout = useLayoutStore();
const steps = useStepsStore();
const hold = useHold(() => props.draft);
const root = ref<HTMLElement | null>(null);
const editor = ref<EditorApi | null>(null);
const reader = ref<ReaderApi | null>(null);
const width = ref(Infinity);
// Unsaved text kept from an editor taken down is still unsaved, though none shows it yet.
const dirty = ref(buffers.has(bufferKey(props.draft, props.name)));
const opened = ref(props.mode !== "read");
const tab = ref<"edit" | "read">("edit");

const file = computed(() => props.name ?? props.draft);
const tex = computed(() => file.value.endsWith(".tex"));
const { text, expect, problem, load, outdated } = useShownText({ draft: () => props.draft, name: () => props.name, tex, reader, held: hold.held, changed: () => emit("changed") });
// The core's gate, as the steps report it: read when the draft opens, after each save, gate and sync.
const unknown = computed(() => (props.name ? [] : (steps.drafts[props.draft]?.entry?.gate?.unknown.map((found) => found.citekey) ?? [])));
const result = useResult(() => props.draft, () => Boolean(props.name), expect, ({ line, citekey }) => (editShown.value ? editAt(line) : reader.value?.target(line, citekey)));
if (!props.name && !steps.drafts[props.draft]) void steps.refresh(props.draft);
const tinted = computed(() => tintOf(props.draft));
// The ranges name the text they were read from; once it changes they would tint the wrong words.
watch(text, (now, before) => {
  if (!props.name && before !== null && now !== before) tinted.value.on = false;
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

// Handed over, the editor goes, and leaves what was not saved in the page's keep until the draft is taken back.
watch(hold.held, (now) => {
  if (!now) return void load(true);
  opened.value = false;
  [wanted.value, claim.value, carry.editLines.value] = [null, null, null];
});
onKept(() => {
  const now = unsavedFiles(props.draft).includes(props.name ?? null);
  if (now === dirty.value) return;
  emit("dirty", (dirty.value = now));
  if (now || opened.value) return;
  // The kept text was saved, or let go, with no editor open to say so.
  void load(true);
  emit("saved", null);
});

const cited = ref<number[] | null>(null);
const at = ref(0);
const landed = watch(reader, async (found) => {
  if (!found || !props.focus) return;
  landed();
  await nextTick();
  const { line, key } = props.focus;
  if (props.name || key === null) return found.target(line, key ?? "");
  cited.value = found.citedLines(key);
  at.value = startAt(cited.value, line, tex.value);
  found.target(line ?? cited.value[0] ?? null, key);
});

function stepTo(index: number): void {
  at.value = index;
  reader.value!.target(cited.value![index]!, props.focus!.key!, false);
}
watch(
  () => props.mode,
  (mode) => (opened.value ||= mode !== "read"),
);

function saved(next: string, gate: GatePayload | null, fingerprint: string): void {
  reread(next, fingerprint);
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
  if (hold.held.value) return hold.tell(props.name);
  if (props.mode === "read") emit("mode", "edit");
  tab.value = "edit";
  opened.value = true;
  wanted.value = line;
}

const offered = computed(() => !props.readOnly && readShown.value && !editShown.value);
const chosen = useChosenBlock(reader, offered, [file, text], editAt);

// A finger has no last place in the editor to go back to by hand: Edit opens where it was reading.
function editInView(event: MouseEvent): void {
  if (offered.value && !hold.held.value && ["touch", "pen"].includes((event as PointerEvent).pointerType)) wanted.value = reader.value?.topLine() ?? null;
}

// Read view's Rephrase: Edit view selects the card's sentence once it is shown and its cards are placed.
const claim = ref<Claim | null>(null);
function rephrase(asked: Claim): void {
  if (hold.held.value) return hold.tell(props.name);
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

// After another write from this page: an editor reads the file again, and Read shows what it read.
async function refresh(): Promise<void> {
  if (!(await editor.value?.moved())) await load();
}

defineExpose({ fits, opened, reload: () => load(), refresh, editAt, editInView, drop: async () => (editor.value ? editor.value.drop() : void buffers.delete(bufferKey(props.draft, props.name))), fingerprint: () => editor.value?.fingerprint() || expect.value });
</script>

<template>
  <div ref="root" class="flex h-full min-h-0 flex-col gap-2">
    <slot name="toolbar" :fits="fits" :dirty="dirty" :expect="expect" :reading="carryable && text === null && problem === null" :edit-in-view="editInView" :carry="carryable && problem === null ? carry.here : null" :carry-blocked="carry.blocked.value" />
    <ResultLine :outcome="result.outcome.value" :gate="quietGate ? null : result.gate.value" @show="result.show" @command="result.command" />
    <ReadingLine v-if="!name" :draft="draft" />
    <slot name="next" :show-missing="result.showMissing" />
    <p v-if="carry.note.value" data-carry-note role="status" class="text-muted-foreground text-sm">{{ carry.note.value }}</p>
    <CarryBanner v-if="carry.result.value && !name" :result="carry.result.value" :blocked="carry.blocked.value" @undone="load()" @changes="carry.changes" />
    <CitationSteps v-if="focus?.key && cited" :citekey="focus.key" :lines="cited" :at="at" @step="stepTo" />
    <p v-if="dirty && !opened && !readOnly" data-kept-text role="status" class="flex flex-wrap items-center gap-2 text-sm">
      <template v-if="hold.held.value">You have unsaved text here. It is kept, and you can open it once the draft is taken back.</template>
      <template v-else>You have unsaved text here.<Button size="sm" variant="outline" @click="emit('mode', 'edit')">Open it in Edit</Button></template>
    </p>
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
            <TexRead v-if="tex" ref="reader" :text="text" :unknown="unknown" :marked="focus?.key ?? undefined" :chosen="chosen.line.value" @chosen="chosen.choose" @edit="editAt" @scrolled="follow(reader, editor)" />
            <MarkdownRead
              v-else
              ref="reader"
              :draft="draft"
              :text="text"
              :unknown="unknown"
              :marked="focus?.key ?? undefined"
              :tint="!name && tinted.on ? tinted.ranges : undefined"
              :shown="tinted.shown"
              :outline="name === OUTLINE_MD"
              :fields="name === EVIDENCE_MD"
              :chosen="chosen.line.value"
              @chosen="chosen.choose"
              @edit="editAt"
              @scrolled="follow(reader, editor)"
            />
            <EditHere v-if="chosen.line.value !== null" :held="hold.held.value" :line="chosen.line.value" v-bind="chosen.place.value" @edit="chosen.edit" @back="chosen.back" />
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
      >
        <template v-if="rewrite.part.value && editor && barLines" #default="{ tools, blocks }">
          <component :is="rewrite.part.value" :draft="draft" :editor="editor" :lines="barLines" :carry="tools" :blocks="blocks" />
        </template>
      </SelectionBar>
    </div>
    <CarryDialog v-if="carry.asked.value" :key="carry.asked.value.id" v-model:open="carry.open.value" :source="draft" :picked="carry.asked.value.picked" :move="carry.asked.value.move" :move-blocked="carry.moveBlocked.value" @done="carry.done" />
  </div>
</template>
