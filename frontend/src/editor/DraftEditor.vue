<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from "vue";

import { Refusal } from "@/api/client";
import { getDossierFile, saveDossierFile } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { GatePayload } from "@/api/generated/draft/gate";
import { loadProblem, OFFLINE } from "@/api/problems";
import AgentAsks from "@/cards/AgentAsks.vue";
import CardPanel from "@/cards/CardPanel.vue";
import { useSourcesType } from "@/cards/sourcesType";
import SeeCoverage from "@/cards/coverage/SeeCoverage.vue";
import { useCoverageType } from "@/cards/coverageType";
import CitePreview from "@/cards/sources/CitePreview.vue";
import SeeSource from "@/cards/sources/SeeSource.vue";
import { useFeedbackType } from "@/cards/feedbackType";
import { useReaderType } from "@/cards/readerType";
import { useRewriteType } from "@/cards/rewriteType";
import { saveCrediting } from "@/cards/save";
import { useSkeletonType } from "@/cards/skeletonType";
import { useStyleRun } from "@/cards/style/run";
import { useStyleType } from "@/cards/styleType";
import type { CardRow, CardType, Claim } from "@/cards/types";
import { useUncitedType } from "@/cards/uncitedType";
import SeeVerbatim from "@/cards/verbatim/SeeVerbatim.vue";
import { useVerbatimType } from "@/cards/verbatimType";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { cspNonce } from "@/lib/nonce";
import { useConsoleStore } from "@/stores/console";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { useHoldsStore } from "@/stores/holds";
import { useOutcomeStore } from "@/stores/outcome";

import { editAnchor } from "./anchor";
import { bufferKey, buffers } from "./buffers";
import type { Editor } from "./codemirror";
import DiscardButton from "./DiscardButton.vue";
import { type Finding, gateFindings, modeOf } from "./findings";
import GateFindings from "./GateFindings.vue";
import MovedChoice from "./MovedChoice.vue";
import { useOutlineMarks } from "./outlineMarks";
import { openEditors } from "./unsaved";
import { useCitekeys } from "./useCitekeys";
import { type OnDisk, useDisk } from "./useDisk";

// `name`: one of the dossier's own files, saved through its route with no gate; none is the draft. `claim`: a card, of
// its type, whose sentence to select once the cards are placed, as Read view's Rephrase asks. `shown`: Edit view is in
// view, so it may start a provenance re-check. `skeleton`: the draft holds points, so what to settle is shown beside them.
const props = withDefaults(defineProps<{ draft: string; name?: string | null; claim?: Claim | null; shown?: boolean; skeleton?: boolean }>(), { name: null, claim: null, shown: true });
const emit = defineEmits<{ saved: [text: string, gate: GatePayload | null, expect: string]; dirty: [dirty: boolean]; scrolled: []; selected: [selected: boolean]; claimed: []; reread: [text: string, expect: string] }>();
const host = ref<HTMLElement | null>(null);
const expect = ref("");
const saved = ref<DraftSaved | null>(null);
const findings = ref<Finding[]>([]);
const revision = ref(0);
const saves = ref(0);
const reads = ref(0);
const view = shallowRef<Editor | null>(null);
const style = useStyleRun(() => props.draft, view, !props.name);
const busy = ref(false);
const agentBound = ref(false);
const dirty = ref(false);
const fill = useFillPrompt();
const [titles, holds] = [useDraftTitlesStore(), useHoldsStore()];
const log = useConsoleStore();
const outcomes = useOutcomeStore();
const outline = useOutlineMarks(props.name, view);
let editor: Editor | null = null;
let loaded = Promise.resolve();
const { problem, theirs, moved } = useDisk({ read, loaded: () => loaded, text: () => (host.value && editor ? editor.text() : null), expect, dirty, take, told: (found) => emit("reread", found.text, found.expect) });
// Read again with each edit: what Keep mine would save.
const mine = computed(() => ({ at: revision.value, text: editor!.text() }).text);
// Fixed at mount: an unsaved buffer belongs to the file this editor opened.
const key = bufferKey(props.draft, props.name);
const source = reactive({ draft: computed(() => props.draft), findings: style.findings, checked: style.checked, recheck: () => style.recheck(), silenced: style.silenced, running: style.running, restyle: () => restyle(editor!.text()), editor: view, revision, saves, reads, enabled: computed(() => !props.name), expect, dirty,
  claim: computed(() => props.claim ?? null), claimed: () => emit("claimed"), eager: computed(() => props.shown) });
const dossier = computed(() => Boolean(props.name));
const { type: sourcesType, sources } = useSourcesType(source);
const types = [...(props.skeleton ? [useSkeletonType(source)] : []), useRewriteType(source), useFeedbackType(source), sourcesType, useStyleType(source), useCoverageType(source), useUncitedType(source), useVerbatimType(source), useReaderType(source)] as CardType[];
const cites = useCitekeys(sources, view, host);
const named = computed(() => props.name ?? titles.titleOf(props.draft));

function unload(event: BeforeUnloadEvent): void {
  event.preventDefault();
}
function setDirty(now: boolean): void {
  dirty.value = now;
  window[now ? "addEventListener" : "removeEventListener"]("beforeunload", unload);
  emit("dirty", now);
}

function read(): Promise<OnDisk> {
  return props.name ? getDossierFile(props.draft, props.name) : getDraftText(props.draft);
}
async function load(): Promise<void> {
  try {
    const kept = buffers.get(key);
    const found = kept ?? (await read());
    expect.value = found.expect;
    const { createEditor } = await import("./codemirror");
    const mode = modeOf(props.name ?? props.draft);
    // Taken down while it loaded: the text stays kept.
    if (!host.value) return;
    editor = createEditor(host.value, found.text, mode, cspNonce(document), () => (setDirty(true), style.typed()), () => revision.value++, () => emit("selected", editor!.selected() !== null), outline, !props.name);
    buffers.delete(key);
    view.value = editor;
    editor.scroller.addEventListener("scroll", () => emit("scrolled"));
    if (kept) setDirty(true);
    if (pending !== null) editor.goto(pending);
    editor.markBase(kept ? (kept.base ?? true) : false);
    reads.value++;
    // Only text that is the file on disk: the style run reads the file, and its columns are that text's.
    if (kept) {
      style.typed();
      void moved();
    } else await restyle(found.text);
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

const anchor = (row: CardRow, type: CardType) => editAnchor(view.value!, row, type);

async function restyle(text: string): Promise<void> {
  if (!dossier.value) await style.run(text);
}

async function check(text: string): Promise<void> {
  editor!.markBase(editor!.text() !== text);
  saves.value++;
  findings.value = gateFindings(saved.value!);
  editor!.show(findings.value);
  await restyle(text);
}

async function refusedSave(error: unknown): Promise<void> {
  const said = loadProblem(error, "Save") ?? OFFLINE;
  problem.value = said;
  if (!dossier.value) outcomes.refused(props.draft, error, expect.value, log.refused("webapp: Save", error, false, "Save"), "Save");
  if (error instanceof Refusal && error.refusal?.reason === "changed") theirs.value = await read().catch(() => null);
}

async function save(over?: string): Promise<void> {
  busy.value = true;
  problem.value = null;
  try {
    const text = editor!.text();
    if (dossier.value) {
      const answered = await saveDossierFile(props.draft, props.name!, text, over ?? expect.value);
      expect.value = answered.expect;
      agentBound.value = answered.agent_bound;
      emit("saved", text, null, answered.expect);
    } else {
      saved.value = await saveCrediting(props.draft, text, over ?? expect.value);
      expect.value = saved.value.expect;
      agentBound.value = saved.value.agent_bound;
      const gate = saved.value.gate as GatePayload;
      emit("saved", text, gate, saved.value.expect);
      outcomes.check(props.draft, gate, saved.value.expect, log.payload(gate, false));
    }
    // The page leaves Edit where another tab's agent turns out to hold the draft.
    holds.told(props.draft, agentBound.value);
    // Left while the save was answering: the text kept is on disk now, or newer than it, and no editor shows it.
    const kept = buffers.get(key);
    if (kept) return void (kept.text === text ? buffers.delete(key) : Object.assign(kept, { expect: expect.value, base: null }));
    // Typed into while the save was answering: those words are not on disk yet.
    setDirty(editor!.text() !== text);
    theirs.value = null;
    problem.value = null;
    if (saved.value) await check(text);
  } catch (error) {
    await refusedSave(error);
  } finally {
    busy.value = false;
  }
}

// The spans shown were the replaced text's; none until the style run over the new text answers.
function replaced(text: string): void {
  editor!.replace(text);
  editor!.markBase(false);
  style.clear();
  reads.value++;
  emit("reread", text, expect.value);
  setDirty(false);
}

function take(found: OnDisk): Promise<void> {
  expect.value = found.expect;
  replaced(found.text);
  return restyle(found.text);
}

function discard(): void {
  void take(theirs.value!);
  theirs.value = null;
  problem.value = null;
}

async function drop(): Promise<void> {
  buffers.delete(key);
  problem.value = null;
  theirs.value = null;
  // Before the read: left while it runs, the discarded text would be kept.
  setDirty(false);
  try {
    await take(await read());
  } catch (error) {
    // Still shown, and still not what is on disk.
    if (host.value) setDirty(true);
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

// A line asked for before the editor has loaded is gone to once it has.
let pending: number | null = null;
function goto(line: number): void {
  if (editor) editor.goto(line);
  else pending = line;
}

function tell(): void {
  const edited = props.name ? `${props.name} in the dossier of ${props.draft}` : props.draft;
  void fill(`I edited ${edited} in the webapp's editor and saved it. Read it again before you change it.`, "Told the agent in the prompt box");
}

openEditors.set(key, { unsaved: () => dirty.value, save: () => save().then(() => (dirty.value ? problem.value : null)) });
onMounted(() => void (loaded = load()));
onBeforeUnmount(() => {
  window.removeEventListener("beforeunload", unload);
  openEditors.delete(key);
  if (dirty.value) buffers.set(key, { text: editor!.text(), expect: expect.value, base: editor!.base() });
  editor?.destroy();
});
defineExpose({
  save,
  drop,
  moved,
  goto,
  selected: () => editor?.selected() ?? null,
  selection: () => editor!.selection(),
  text: () => editor!.text(),
  unsaved: () => dirty.value,
  fingerprint: () => expect.value,
  deselect: () => editor!.deselect(),
  focus: () => editor!.focus(),
  cursorLine: () => editor?.cursorLine() ?? null,
  topLine: () => editor?.topLine() ?? 1,
  scrollToLine: (line: number) => editor?.scrollToLine(line),
});
</script>

<template>
  <section class="flex h-full min-h-0 flex-1 flex-col gap-2" :aria-label="name ? `Editor for ${name}` : 'Draft editor'">
    <div class="flex flex-wrap items-center gap-2">
      <Button size="sm" data-editor-save :disabled="busy" @click="save()">Save</Button>
      <DiscardButton v-if="dirty && !theirs" :what="named" @discard="drop" />
      <span class="text-muted-foreground text-xs">{{ dirty ? "Unsaved changes" : "Saved on disk" }}</span>
      <AgentAsks v-if="view && !dossier" :draft="draft" :dirty="dirty" :cursor="view.cursorLine" />
    </div>
    <CardPanel :draft="draft" view="edit" :types="types" :anchor="anchor" :revision="revision" :scroller="view?.scroller ?? null" @dots="(dots, reopen) => view!.dots(dots, reopen)">
      <div ref="host" data-editor class="min-h-40 min-w-0 flex-1 overflow-hidden rounded-md border" />
    </CardPanel>
    <SeeSource />
    <CitePreview :host="cites" />
    <SeeCoverage />
    <SeeVerbatim />
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <MovedChoice v-if="theirs" :mine="mine" :theirs="theirs.text" @discard="discard" @keep="save(theirs.expect)" />
    <div v-if="saved?.snapshot || agentBound" role="status" class="flex flex-col gap-1 text-sm">
      <p v-if="saved?.snapshot">A snapshot was taken first: {{ saved.snapshot }}.</p>
      <p v-if="agentBound">
        The agent bound to this draft has not been told.
        <Button variant="link" size="sm" @click="tell">Tell the agent</Button>
      </p>
    </div>
    <p v-for="said in [style.problem.value, style.unchecked.value].filter(Boolean)" :key="said!" role="status" class="text-muted-foreground text-xs">{{ said }}</p>
    <GateFindings :findings="findings" @go="goto" />
  </section>
</template>
