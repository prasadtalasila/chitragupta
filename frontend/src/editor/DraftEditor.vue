<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from "vue";

import { Refusal } from "@/api/client";
import { getDossierFile, saveDossierFile } from "@/api/dossierFile";
import { getDraftText, getStyle } from "@/api/draftText";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { GatePayload } from "@/api/generated/draft/gate";
import { loadProblem } from "@/api/problems";
import CardPanel from "@/cards/CardPanel.vue";
import { useSourcesType } from "@/cards/sourcesType";
import SeeCoverage from "@/cards/coverage/SeeCoverage.vue";
import { useCoverageType } from "@/cards/coverageType";
import SeeSource from "@/cards/sources/SeeSource.vue";
import FeedbackAsk from "@/cards/feedback/FeedbackAsk.vue";
import { saveCrediting } from "@/cards/feedback/save";
import { useFeedbackType } from "@/cards/feedbackType";
import { useStyleType } from "@/cards/styleType";
import type { CardRow, CardType, Claim } from "@/cards/types";
import { useUncitedType } from "@/cards/uncitedType";
import SeeVerbatim from "@/cards/verbatim/SeeVerbatim.vue";
import { useVerbatimType } from "@/cards/verbatimType";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { cspNonce } from "@/lib/nonce";
import { useDraftTitlesStore } from "@/stores/draftTitles";

import { editAnchor } from "./anchor";
import { bufferKey, buffers } from "./buffers";
import type { Editor } from "./codemirror";
import DiscardButton from "./DiscardButton.vue";
import { type Finding, gateFindings, modeOf, type StyleFinding, styleFindings } from "./findings";
import { useOutlineMarks } from "./outlineMarks";

const MOVED = /changed on disk since you opened it/;
const OFFLINE = "The server is not answering.";

// `name`: one of the dossier's own files, saved through its route with no gate; none is the draft. `claim`: a card, of
// its type, whose sentence to select once the cards are placed, as Read view's Rephrase asks. `shown`: Edit view is in
// view, so it may start a provenance re-check.
const props = withDefaults(defineProps<{ draft: string; name?: string | null; claim?: Claim | null; shown?: boolean }>(), { name: null, claim: null, shown: true });
const emit = defineEmits<{ saved: [text: string, gate: GatePayload | null, expect: string]; dirty: [dirty: boolean]; scrolled: []; selected: [selected: boolean]; claimed: []; reread: [text: string, expect: string] }>();
const host = ref<HTMLElement | null>(null);
const expect = ref("");
const problem = ref<string | null>(null);
const saved = ref<DraftSaved | null>(null);
const findings = ref<Finding[]>([]);
const style = ref<StyleFinding[]>([]);
const revision = ref(0);
const saves = ref(0);
const reads = ref(0);
const view = shallowRef<Editor | null>(null);
const styleProblem = ref<string | null>(null);
const busy = ref(false);
const agentBound = ref(false);
const dirty = ref(false);
// The version on disk after a refused save: what Compare shows and Keep mine replaces.
const theirs = ref<{ text: string; expect: string } | null>(null);
const mine = ref("");
const comparing = ref(false);
const replacing = ref(false);
const fill = useFillPrompt();
const titles = useDraftTitlesStore();
const outline = useOutlineMarks(props.name, view);
let editor: Editor | null = null;
// Fixed at mount: an unsaved buffer belongs to the file this editor opened.
const key = bufferKey(props.draft, props.name);
const source = reactive({ draft: computed(() => props.draft), findings: style, editor: view, revision, saves, reads, enabled: computed(() => !props.name), expect, dirty,
  claim: computed(() => props.claim ?? null), claimed: () => emit("claimed"), eager: computed(() => props.shown) });
const dossier = computed(() => Boolean(props.name));
const types = [useFeedbackType(source), useSourcesType(source), useStyleType(source), useCoverageType(source), useUncitedType(source), useVerbatimType(source)] as CardType[];
const named = computed(() => props.name ?? titles.titleOf(props.draft));

function setDirty(now: boolean): void {
  dirty.value = now;
  emit("dirty", now);
}

function read(): Promise<{ text: string; expect: string }> {
  return props.name ? getDossierFile(props.draft, props.name) : getDraftText(props.draft);
}
// Read only once a save has answered; the save gates its one draft, so the gate holds one file.
const gateSaid = computed(() => {
  const { problem, files } = saved.value!.gate;
  const file = files[0]!;
  const verdict = file.ok ? `The gate passes: ${file.citations} citations.` : `The gate fails: ${file.unknown.length} citekeys are not in the ledger.`;
  return problem ? `${problem} ${verdict}` : verdict;
});

async function load(): Promise<void> {
  try {
    const kept = buffers.get(key);
    buffers.delete(key);
    const found = kept ?? (await read());
    expect.value = found.expect;
    const { createEditor } = await import("./codemirror");
    const mode = modeOf(props.name ?? props.draft);
    editor = createEditor(host.value!, found.text, mode, cspNonce(document), () => setDirty(true), () => revision.value++, () => emit("selected", editor!.selected() !== null), outline);
    view.value = editor;
    editor.scroller.addEventListener("scroll", () => emit("scrolled"));
    if (kept) setDirty(true);
    if (pending !== null) editor.goto(pending);
    editor.markBase(Boolean(kept));
    reads.value++;
    // Only text that is the file on disk: the style run reads the file, and its columns are that text's.
    if (!kept) await restyle(found.text);
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

const anchor = (row: CardRow, type: CardType) => editAnchor(view.value!, row, type);

// `text`: what the style run reads. Typed over before it answers, the spans already shown are kept instead.
async function restyle(text: string): Promise<void> {
  if (dossier.value) return;
  styleProblem.value = null;
  try {
    const payload = await getStyle(props.draft);
    if (editor!.text() !== text) return;
    const found = styleFindings(payload, text);
    editor!.mark(found);
    style.value = found;
  } catch (error) {
    styleProblem.value = `draft style could not run: ${loadProblem(error, "list") ?? OFFLINE}`;
  }
}

async function check(text: string): Promise<void> {
  editor!.markBase(editor!.text() !== text);
  saves.value++;
  findings.value = gateFindings(saved.value!);
  editor!.show(findings.value);
  await restyle(text);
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
      saved.value = await saveCrediting(editor!, props.draft, text, over ?? expect.value);
      expect.value = saved.value.expect;
      agentBound.value = saved.value.agent_bound;
      emit("saved", text, saved.value.gate as GatePayload, saved.value.expect);
    }
    // Typed into while the save was answering: those words are not on disk yet.
    setDirty(editor!.text() !== text);
    theirs.value = null;
    if (saved.value) await check(text);
  } catch (error) {
    const said = loadProblem(error, "list") ?? OFFLINE;
    problem.value = said;
    if (error instanceof Refusal && MOVED.test(said)) {
      mine.value = editor!.text();
      theirs.value = await read().catch(() => null);
    }
  } finally {
    busy.value = false;
    replacing.value = false;
  }
}

// The spans shown were the replaced text's; none until the style run over the new text answers.
function replaced(text: string): void {
  editor!.replace(text);
  editor!.markBase(false);
  editor!.mark([]);
  style.value = [];
  reads.value++;
  emit("reread", text, expect.value);
  setDirty(false);
}

function discard(): void {
  const { text } = theirs.value!;
  expect.value = theirs.value!.expect;
  replaced(text);
  theirs.value = null;
  problem.value = null;
  void restyle(text);
}

async function drop(): Promise<void> {
  buffers.delete(key);
  problem.value = null;
  try {
    const found = await read();
    expect.value = found.expect;
    replaced(found.text);
    await restyle(found.text);
  } catch (error) {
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

onMounted(load);
onBeforeUnmount(() => {
  if (dirty.value) buffers.set(key, { text: editor!.text(), expect: expect.value });
  editor?.destroy();
});
defineExpose({
  save,
  drop,
  goto,
  selected: () => editor?.selected() ?? null,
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
      <FeedbackAsk v-if="view && !dossier" :draft="draft" :dirty="dirty" :cursor="view.cursorLine" />
    </div>
    <CardPanel view="edit" :types="types" :anchor="anchor" :revision="revision" :scroller="view?.scroller ?? null" @dots="(dots, reopen) => view!.dots(dots, reopen)">
      <div ref="host" data-editor class="min-h-40 min-w-0 flex-1 overflow-hidden rounded-md border" />
    </CardPanel>
    <SeeSource />
    <SeeCoverage />
    <SeeVerbatim />
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <div v-if="theirs" data-moved class="flex flex-wrap gap-2">
      <Button variant="outline" size="sm" @click="comparing = !comparing">Compare</Button>
      <Button variant="outline" size="sm" @click="discard">Discard mine</Button>
      <Button v-if="!replacing" variant="outline" size="sm" @click="replacing = true">Keep mine</Button>
      <template v-else>
        <span class="text-sm">This replaces the version on disk.</span>
        <Button size="sm" data-replace @click="save(theirs.expect)">Replace it</Button>
        <Button variant="outline" size="sm" @click="replacing = false">Cancel</Button>
      </template>
    </div>
    <div v-if="theirs && comparing" class="grid grid-cols-2 gap-2 text-xs" aria-label="Compare">
      <pre class="max-h-64 overflow-auto rounded-md border p-2 whitespace-pre-wrap" aria-label="Yours">{{ mine }}</pre>
      <pre class="max-h-64 overflow-auto rounded-md border p-2 whitespace-pre-wrap" aria-label="On disk">{{ theirs.text }}</pre>
    </div>
    <div v-if="saved || agentBound" role="status" class="flex flex-col gap-1 text-sm">
      <template v-if="saved">
        <p>{{ gateSaid }}</p>
        <p v-if="saved.snapshot">A snapshot was taken first: {{ saved.snapshot }}.</p>
      </template>
      <p v-if="agentBound">
        The agent bound to this draft has not been told.
        <Button variant="link" size="sm" @click="tell">Tell the agent</Button>
      </p>
    </div>
    <p v-if="styleProblem" class="text-muted-foreground text-xs">{{ styleProblem }}</p>
    <ul v-if="findings.length" aria-label="Findings" class="flex max-h-40 flex-col gap-1 overflow-y-auto text-xs">
      <li v-for="(found, index) in findings" :key="index">
        <Button variant="ghost" size="sm" class="h-auto justify-start py-0.5 text-start" @click="goto(found.line)">
          Line {{ found.line }} · {{ found.source }}: {{ found.message }}
        </Button>
      </li>
    </ul>
  </section>
</template>
