<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, provide, ref, watch } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import { Button } from "@/components/ui/button";
import { useAskAgent } from "@/composables/useAskAgent";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { useConnectionStore } from "@/stores/connection";
import { useDetailStore } from "@/stores/detail";
import { useShellStore } from "@/stores/shell";
import { isStale, readerView, usePaperStore } from "@/stores/paper";

import { FIGURES_WAIT_MS, IMAGES, placed } from "./figures";
import { countOf, plural } from "./labels";
import PassageFeed, { type Marked } from "./PassageFeed.vue";
import { shortCount, shownIndexes } from "./short";
import { usePaperPdf } from "./usePaperPdf";
import ViewSwitch from "./ViewSwitch.vue";

// pdf.js and the PDF routes' validators, loaded with the first PDF opened.
const PaperPdf = defineAsyncComponent(() => import("./PaperPdf.vue"));

// `under`: the title is always on a line below the caller's buttons, which leave it no room beside them.
// `only`: the passages a focused view shows, in place of the feed's own; `marked`: one passage highlighted under a header.
const props = defineProps<{ citekey: string; only?: readonly number[] | null; marked?: Marked | null; under?: boolean }>();
const shell = useShellStore();
const emit = defineEmits<{ loaded: [payload: PaperPayload] }>();
const SELECT_FIRST = "Select a passage first";
const paper = usePaperStore();
const connection = useConnectionStore();
const detail = useDetailStore();
const entry = computed(() => paper.entries[props.citekey]);
const loaded = computed(() => readerView(entry.value));
const payload = computed(() => entry.value?.payload ?? null);
const stale = computed(() => isStale(entry.value, connection.link));
const feed = ref<InstanceType<typeof PassageFeed> | null>(null);
// Read only while a paper is ready; one loaded again may hold fewer passages than the one selected before.
const selected = computed<number | null>(() => {
  const index = paper.selected[props.citekey];
  return index !== undefined && index < payload.value!.passages.length ? index : null;
});
const ask = useAskAgent();
const showShort = computed(() => paper.showShort[props.citekey] === true);
const floor = computed(() => (showShort.value ? 0 : connection.minPassageChars));
const shorts = computed(() => shortCount(payload.value!, connection.minPassageChars));
// Hidden passages keep their indexes: the feed renders these, and selection, Ask agent and marks are unchanged.
const rows = computed(() => {
  if (props.only) return props.only;
  const kept = [...(paper.revealed[props.citekey] ?? []), ...(selected.value === null ? [] : [selected.value]), ...(props.marked ? [props.marked.index] : [])];
  return shownIndexes(payload.value!, floor.value, kept);
});
const line = computed(() => detail.figures[props.citekey]);
const index = computed(() => line.value?.payload ?? null);
const figures = computed(() => placed(index.value?.figures ?? [], rows.value, Boolean(props.only)));
const figuresNote = computed(() => {
  if (line.value?.state === "error" || line.value?.state === "offline") return "The figures could not load.";
  return index.value?.figures === null ? `Figures are not shown: ${index.value.reason}` : null;
});
provide(IMAGES, computed(() => (void index.value, new Map<string, Promise<string>>())));
const pdf = usePaperPdf(() => (loaded.value === "ready" || loaded.value === "empty" ? payload.value : null));
const { view: shape, why: noPdf, blob, failed: pdfFailed } = pdf;
// The figures, their note and the header's words on the PDF would move the passages under the pointer if they came after
// them; once drawn they stay.
const drawnFor = ref<string | null>(null);
const answered = computed(() => noPdf.value !== "" && (Boolean(props.only) || (line.value !== undefined && line.value.state !== "loading")));
const view = computed(() => (loaded.value === "ready" && drawnFor.value !== props.citekey ? "loading" : loaded.value));
let wait: ReturnType<typeof setTimeout> | undefined;
watch(
  [loaded, answered, () => props.citekey],
  ([found, done, citekey]) => {
    clearTimeout(wait);
    if (found !== "ready" || drawnFor.value === citekey) return;
    if (done) drawnFor.value = citekey;
    else wait = setTimeout(() => (drawnFor.value = citekey), FIGURES_WAIT_MS);
  },
  { immediate: true },
);
onBeforeUnmount(() => clearTimeout(wait));
const switched = computed(() => view.value === "ready" || view.value === "empty");
const inPdf = computed(() => switched.value && shape.value === "pdf");
// The cited passage's page, else that of the passage at the top of the text.
const pdfPage = computed(() => {
  const at = props.marked?.index ?? paper.place[props.citekey]?.index ?? 0;
  return payload.value!.passages.slice(at).find((passage) => passage.page !== null)?.page ?? 1;
});
const hidden = computed(() => payload.value!.passages.length - rows.value.length);

// A scroll asked for while the passages wait for the figure index is made once they are drawn.
let held: [index: number, align?: "auto" | "start"] | null = null;
function scrollToPassage(index: number, align?: "auto" | "start"): void {
  if (feed.value) feed.value.scrollToPassage(index, align);
  else held = [index, align];
}
watch(
  feed,
  async (found) => {
    const asked = held;
    held = null;
    if (!found || !asked) return;
    await nextTick();
    found.scrollToPassage(...asked);
  },
  { flush: "post" },
);
watch(() => props.citekey, (citekey) => ((held = null), void paper.open(citekey)), { immediate: true });
const wanted = computed(() => (loaded.value === "ready" && line.value === undefined ? props.citekey : null));
watch(wanted, (citekey) => citekey !== null && void detail.read("figures", citekey), { immediate: true });
onBeforeUnmount(() => paper.close(props.citekey));
watch(() => (view.value === "loading" ? null : payload.value), (found) => found && emit("loaded", found), { immediate: true });
// No timer of its own: a paper that could not load is asked for again when the server answers.
watch(
  () => connection.link,
  (link) => {
    if (link === "connected" && entry.value?.state === "offline") void paper.retry(props.citekey);
    if (link === "connected" && line.value?.state === "offline") void detail.read("figures", props.citekey);
  },
);

// The person's own words about the paper, sent as typed; the summary is theirs, never a passage's text.
async function writeSummary(): Promise<void> {
  const summary = { name: "summary", label: "Summary", required: true, multiline: true };
  try {
    const result = await confirmThen("/api/draft/tldr/write", { citekey: props.citekey }, { action: "Write the summary", field: summary });
    if (result !== null) shell.said = `Summary of ${props.citekey} written.`;
  } catch (error) {
    shell.said = writeProblem(error);
  }
}

defineExpose({
  focusPassage: (index: number) => feed.value?.focusPassage(index),
  scrollToPassage,
});
</script>

<template>
  <!-- It scrolls as a whole only in a window too short for its header and the least of the text or the PDF. -->
  <div class="@container -mx-1 flex h-full min-h-0 flex-col overflow-y-auto p-1" :aria-busy="view === 'loading' || undefined">
    <!-- The caller's button can be pressed before the paper loads, so nothing that comes with the paper may move it: where there is no
         room beside it the title goes under it, and the paper's own buttons are on a line below. -->
    <header class="mb-2 flex shrink-0 flex-wrap items-start gap-2">
      <slot name="start" />
      <div :class="['min-w-0 flex-1', $slots.end ? ['order-1 basis-full', !under && '@lg:order-none @lg:basis-48'] : 'basis-48']">
        <h3 data-reader-heading tabindex="-1" class="text-base font-semibold break-words">{{ payload?.title ?? payload?.citekey ?? citekey }}</h3>
        <p class="text-muted-foreground text-xs">
          {{ payload && view !== "loading" ? `${payload.citekey} · ${countOf(payload)}` : citekey }}<template v-if="switched && noPdf"> · <span data-no-pdf>{{ noPdf }}</span></template>
        </p>
      </div>
      <div v-if="$slots.end" class="ms-auto shrink-0"><slot name="end" /></div>
      <div v-if="switched" :class="['flex flex-wrap items-start gap-2', $slots.end && 'order-1 basis-full']">
        <ViewSwitch v-model="shape" :why="noPdf" />
        <template v-if="view === 'ready'">
          <template v-if="!inPdf">
            <!-- The reason keeps its room once a passage is selected, or the row could lose a line and move the text under the pointer. -->
            <span v-if="selected !== null" class="inline-flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <Button variant="outline" size="sm" @click="ask(payload!, selected)">Ask agent</Button>
              <span aria-hidden="true" class="invisible text-xs">{{ SELECT_FIRST }}</span>
            </span>
            <UnavailableButton v-else :why="SELECT_FIRST">Ask agent</UnavailableButton>
          </template>
          <Button variant="outline" size="sm" data-write-summary @click="writeSummary">Write summary</Button>
        </template>
      </div>
    </header>
    <div role="status" class="shrink-0">
      <p v-if="stale" class="mb-2 rounded-md border p-2">
        The server is not answering; this text was loaded earlier.
      </p>
      <p v-if="view === 'loading'">Loading the paper…</p>
      <template v-else-if="view === 'empty' && !inPdf">
        <p>No passages to show for {{ citekey }}.</p>
        <p class="text-muted-foreground">{{ payload?.reason }}</p>
      </template>
      <p v-else-if="view === 'error'">{{ entry?.problem }}</p>
      <p v-else-if="view === 'offline'">The paper cannot load while the server is not answering.</p>
    </div>
    <p v-if="view === 'ready' && !inPdf && !only && (showShort ? shorts : hidden) > 0" class="text-muted-foreground mb-2 flex shrink-0 items-center gap-2 text-xs">
      <template v-if="showShort">
        {{ plural(shorts, "short passage") }} shown
        <Button variant="outline" size="sm" aria-label="Hide short passages" @click="paper.setShowShort(citekey, false)">
          Hide
        </Button>
      </template>
      <template v-else>
        {{ plural(hidden, "short passage") }} hidden
        <Button variant="outline" size="sm" aria-label="Show short passages" @click="paper.setShowShort(citekey, true)">
          Show
        </Button>
      </template>
    </p>
    <p v-if="view === 'ready' && !inPdf && !only && figuresNote" data-figures-note class="text-muted-foreground mb-2 shrink-0 text-xs wrap-anywhere">{{ figuresNote }}</p>
    <Button
      v-if="view === 'error' || view === 'offline'"
      variant="outline"
      size="sm"
      class="mt-2 self-start"
      @click="paper.retry(citekey)"
    >
      Try again
    </Button>
    <template v-if="inPdf">
      <PaperPdf v-if="blob" :key="citekey" :citekey="citekey" :payload="payload!" :blob="blob" :changed="pdf.changed.value" :start="pdfPage" :cited="marked && !marked.page ? marked.index : null" />
      <template v-else-if="pdfFailed">
        <p role="alert" class="text-destructive text-sm">The PDF could not load.</p>
        <Button variant="outline" size="sm" class="mt-2 self-start" @click="pdf.load()">Try again</Button>
      </template>
      <p v-else role="status" class="text-sm">Loading the PDF…</p>
    </template>
    <template v-else-if="view === 'ready'">
      <slot name="before" />
      <PassageFeed :key="citekey" ref="feed" :citekey="citekey" :payload="payload!" :rows="rows" :placed="figures" :marked="marked" @ask="(index) => ask(payload!, index)" />
      <slot name="after" />
    </template>
  </div>
</template>
