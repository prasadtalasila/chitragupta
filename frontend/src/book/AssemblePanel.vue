<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import { showSpec } from "@/api/book";
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import { Button } from "@/components/ui/button";
import { clock, sizeOf } from "@/outputs/stamps";
import RunsView from "@/runs/RunsView.vue";
import { type Options, useAssembleStore } from "@/stores/assemble";
import { useBookStore } from "@/stores/book";

import BookNext from "./BookNext.vue";
import BookResult from "./BookResult.vue";
import AssembleStart from "./AssembleStart.vue";
import AssembleSteps from "./AssembleSteps.vue";
import { checks, currentRun, elapsed, fileGroups, findings, progress, ready, totalSize, viewOf } from "./assemble";
import { BOOK_ROWS, UNION } from "./rows";
import { stageNext } from "./stages";
import { bookStageUrl, STAGE_NAMES } from "./stageUrl";

const props = defineProps<{ pipeline: SpecPipelinePayload; book: string }>();
const store = useAssembleStore();
const books = useBookStore();
const author = ref<string | null>(null);
const asking = ref(false);
const now = ref(new Date());
const ticking = setInterval(() => (now.value = new Date()), 1000);

const live = computed(() => store.running && store.job!.subject === props.book);
const run = computed(() => (live.value ? currentRun(store.assembly, store.job!.started_at) : store.assembly));
const view = computed(() => viewOf(run.value, live.value));
const before = computed(() => checks(props.pipeline, author.value));
const elsewhere = computed(() => (store.running && !live.value ? `Another book is being assembled: ${store.job!.subject}.` : null));
// Read before this run began, so it says nothing of it.
const next = computed(() => (live.value ? null : stageNext(props.pipeline, "assemble")));
const can = computed(() => next.value !== null && ready(before.value) && !elsewhere.value && !store.starting);
const stopped = computed(() => (view.value === "stopped" ? run.value!.stopped_at : null));
const built = computed(() => (view.value === "done" && run.value!.files.some((file) => file.path === "book.tex") ? `${run.value!.folder}/book.tex` : null));
const checked = computed(() => (run.value ? { title: "What the assembly found", lines: findings(run.value) } : null));

async function load(): Promise<void> {
  try {
    author.value = (await showSpec(props.book)).author;
  } catch {
    author.value = null;
  }
}

function begin(options: Options): void {
  void store.start(props.book, options);
}

onMounted(() => {
  void store.attach(props.book);
  void load();
});

watch(
  () => props.book,
  () => {
    void store.attach(props.book);
    void load();
  },
);

// The run in a terminal is over: the status file is read again.
watch(next, (now) => {
  if (now && run.value?.state === "running") void store.attach(props.book);
});

onBeforeUnmount(() => {
  store.detach();
  clearInterval(ticking);
});
</script>

<template>
  <div class="flex flex-col gap-3 text-sm" data-assemble>
    <p v-if="store.notice" role="alert" class="text-destructive" data-assemble-notice>{{ store.notice }}</p>
    <p v-if="store.offline" role="status" class="text-muted-foreground" data-assemble-offline>The server is not answering; this page asks again.</p>

    <BookNext v-if="next" :next="next" :book="book">
      <template v-if="next.stage === 'assemble'" #default>
        <p v-if="elsewhere" class="text-muted-foreground" data-why>{{ elsewhere }}</p>
        <Button class="min-h-11" data-assemble-start :disabled="!can" @click="asking = true">Assemble…</Button>
      </template>
      <template v-else-if="next.rule === 'run-failed'" #default>
        <Button as-child class="min-h-11" data-next-go><RouterLink :to="bookStageUrl(next.stage!, book)">Fix it on {{ STAGE_NAMES[next.stage!] }} ▸</RouterLink></Button>
      </template>
    </BookNext>

    <template v-if="view === 'running'">
      <section aria-label="Assembly" role="status" class="flex flex-wrap items-center gap-3 rounded-md border p-3" data-running>
        <p class="min-w-0 flex-1">
          <strong>Assembling.</strong>
          <template v-if="run"> {{ progress(run) }} · started {{ clock(run.started, now) }} · {{ elapsed(run.started, null, now) }}</template>
          <template v-else> Starting…</template>
        </p>
        <Button variant="outline" data-assemble-stop :disabled="store.stopping || store.job!.state !== 'running'" @click="store.stop()">{{ store.job!.state === "cancelling" ? "Stopping…" : "Stop" }}</Button>
      </section>
      <AssembleSteps v-if="run" :assembly="run" />
    </template>

    <template v-else>
      <section v-if="view === 'done'" aria-label="Assembly" class="flex flex-wrap items-center gap-3 rounded-md border p-3" data-done>
        <p class="min-w-0 flex-1">
          <strong>Assembled</strong> at {{ clock(run!.ended!, now) }}<template v-if="run!.pdf?.pages"> · {{ run!.pdf.pages }} pages</template> · {{ run!.steps.filter((step) => step.state !== "skipped").length }} steps<template v-if="run!.steps.some((step) => step.state === 'skipped')">, {{ run!.steps.filter((step) => step.state === "skipped").length }} not run</template>
        </p>
      </section>
      <section v-else-if="stopped || run" aria-label="Assembly" role="alert" class="flex flex-wrap items-center gap-3 rounded-md border p-3" data-stopped>
        <p v-if="stopped" class="min-w-0 flex-1"><strong>Stopped at step {{ run!.steps.find((step) => step.id === stopped!.step)!.number }}.</strong> {{ stopped.message }}</p>
        <p v-else-if="!next" class="min-w-0 flex-1"><strong>An assembly of this book is under way</strong> in a terminal.</p>
        <p v-else class="min-w-0 flex-1">The last assembly was {{ run!.state === "interrupted" ? "stopped" : "cut off, by the webapp stopping or from another terminal" }}.</p>
      </section>

      <section v-if="view !== 'done'" aria-label="Before assembling" class="rounded-md border p-3" data-before>
        <h3 class="text-muted-foreground text-xs font-semibold uppercase">Before assembling</h3>
        <ul class="flex flex-col gap-1">
          <li v-for="found in before" :key="found.id" class="flex flex-wrap items-center gap-2" :data-check="found.id" :data-ok="found.ok">
            <span aria-hidden="true">{{ found.ok ? "✔" : "✗" }}</span>
            <span class="sr-only">{{ found.ok ? "holds:" : "does not hold:" }}</span>
            <strong>{{ found.label }}</strong>
            <span class="text-muted-foreground text-xs">{{ found.note }}</span>
            <Button v-if="!found.ok && found.id !== 'author' && found.stage !== next?.stage" as-child size="sm" variant="outline" class="ms-auto"><RouterLink :to="bookStageUrl(found.stage, book)">{{ STAGE_NAMES[found.stage] }} ▸</RouterLink></Button>
          </li>
        </ul>
      </section>
      <section v-if="view !== 'done'" aria-label="What the assembly writes" class="rounded-md border p-3">
        <h3 class="text-muted-foreground text-xs font-semibold uppercase">What the assembly writes</h3>
        <p>book.tex, book.md, bibliography.bib, preamble.tex and copyright.tex (copied from the outline's folder, if present), the glossary, symbols, index-terms and solutions pages, one fragment per chapter, book.pdf after the LaTeX runs, one PDF per chapter, appendix and preface, and each chapter's Markdown and Word. It writes no prose and changes no chapter.</p>
      </section>

      <div v-if="next?.stage !== 'assemble'" class="flex flex-wrap items-center gap-3">
        <Button data-assemble-start variant="outline" :aria-disabled="!can || undefined" :disabled="!can" @click="asking = true">{{ view === "done" ? "Assemble again" : "Assemble…" }}</Button>
        <p v-if="elsewhere" class="text-muted-foreground" data-why>{{ elsewhere }}</p>
      </div>

      <AssembleSteps v-if="view === 'stopped' && run" :assembly="run" />

      <template v-if="view === 'done'">
        <section aria-label="Generated files" class="rounded-md border p-3" data-files>
          <h3 class="text-muted-foreground text-xs font-semibold uppercase">Generated files · {{ sizeOf(totalSize(run!.files)) }}</h3>
          <dl class="flex flex-col gap-2">
            <div v-for="group in fileGroups(run!.files)" :key="group.label" :data-group="group.label">
              <dt class="font-semibold">{{ group.label }}</dt>
              <dd v-for="file in group.files" :key="file.path" class="flex flex-wrap gap-3 ps-3 text-xs"><span class="min-w-0 flex-1 break-all">{{ file.path }}</span><span>{{ sizeOf(file.size) }}</span><span>{{ clock(file.modified, now) }}</span></dd>
            </div>
          </dl>
        </section>
        <BookResult v-if="checked" :result="checked" />
        <details v-if="built" class="rounded-md border p-3" data-book-union>
          <summary class="cursor-pointer">Did every paper the chapters cite reach the book?</summary>
          <RunsView :key="`${built} ${run!.ended}`" class="mt-2" :runs="[UNION]" :fixed="{ draft: built, formats: 'md' }" :labels="{ [UNION]: 'Check the book' }" title="Union" />
        </details>
      </template>
      <BookResult v-else-if="checked && stopped" :result="checked" />
    </template>

    <details class="rounded-md border p-3">
      <summary class="cursor-pointer">Single steps</summary>
      <p class="text-muted-foreground text-xs">The same commands the assembly runs, one at a time.</p>
      <RunsView :runs="BOOK_ROWS.assemble!" :fixed="{ book: pipeline.book }" title="Single steps" @wrote="books.refresh(book)" />
    </details>
    <AssembleStart v-model:open="asking" :title="pipeline.title ?? book" :author="author" @confirm="begin" />
  </div>
</template>
