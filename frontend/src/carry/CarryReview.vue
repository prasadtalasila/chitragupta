<script setup lang="ts">
import { computed } from "vue";

import type { CarryPayload } from "@/api/generated/draft/carry";

import CarryBook from "./CarryBook.vue";
import { blockCount, EVIDENCE, FILE_ACTIONS, nameOf, WRITES } from "./labels";

const props = defineProps<{ plan: CarryPayload; twins: Readonly<Record<string, string>>; busy: boolean }>();
const emit = defineEmits<{ tick: [subject: string, bring: boolean]; spec: [add: boolean]; go: [] }>();

const brought = computed(() => props.plan.choices.filter((choice) => choice.flag === "--on-ref"));
const reopened = computed(() => new Map(props.plan.reopened.map((paper) => [paper.citekey, paper])));
const dossier = computed(() => props.plan.writes.filter((write) => write.path !== props.plan.target && write.path !== props.plan.source));
const heading = "text-muted-foreground mb-1 text-xs font-semibold tracking-wide uppercase";
</script>

<template>
  <div class="grid gap-4 text-sm md:grid-cols-2">
    <div class="flex min-w-0 flex-col gap-4">
      <section data-review="text">
        <h3 :class="heading">Text · {{ blockCount(plan.text) }} {{ blockCount(plan.text) === 1 ? "block" : "blocks" }}</h3>
        <pre tabindex="0" aria-label="The carried text" class="bg-kept/40 border-kept-foreground max-h-60 overflow-auto rounded-md border-l-4 p-2 font-mono text-xs whitespace-pre-wrap">{{ plan.text }}</pre>
        <p class="text-muted-foreground mt-1 text-xs">Headings are copied as written; numbers are not renumbered.</p>
        <p v-if="plan.selection.snapped" data-snapped class="text-muted-foreground text-xs">The selection began or ended inside a block, so the whole block is carried.</p>
      </section>
      <section v-if="plan.files.length" data-review="files">
        <h3 :class="heading">Figures and images · {{ plan.files.length }}</h3>
        <ul class="flex flex-col gap-2">
          <li v-for="found in plan.files" :key="found.ref" class="flex flex-wrap gap-3 rounded-md border p-2">
            <pre v-if="twins[found.ref] !== undefined" data-twin tabindex="0" :aria-label="`${nameOf(found.ref)}, its .txt twin`" class="bg-muted max-h-40 min-w-32 overflow-auto rounded border p-2 font-mono text-xs">{{ twins[found.ref] }}</pre>
            <p class="min-w-0 flex-1"><b class="break-all">{{ nameOf(found.target) }}</b> — {{ FILE_ACTIONS[found.action] }}</p>
          </li>
        </ul>
        <p class="text-muted-foreground mt-1 text-xs">A figure's preview is its .txt twin; the TikZ render stays in Render.</p>
      </section>
      <section v-if="brought.length" data-review="brought">
        <h3 :class="heading">Brought along · cited by the blocks, outside them</h3>
        <div class="flex flex-col gap-1 rounded-md border p-2">
          <label v-for="choice in brought" :key="choice.subject" class="flex items-center gap-2">
            <input type="checkbox" :checked="choice.taken === 'bring'" :disabled="busy" :data-brought="choice.subject" @change="emit('tick', choice.subject, ($event.target as HTMLInputElement).checked)" />
            {{ choice.subject }}<span v-if="choice.taken !== 'bring'" class="text-muted-foreground text-xs">(left behind: its reference prints unresolved)</span>
          </label>
        </div>
      </section>
      <section v-if="plan.math.length" data-review="math">
        <h3 :class="heading">Mathematics · {{ plan.math.length }} math.md {{ plan.math.length === 1 ? "row" : "rows" }}</h3>
        <ul class="rounded-md border p-2 font-mono text-xs"><li v-for="row in plan.math" :key="row">{{ row }}</li></ul>
      </section>
    </div>
    <div class="flex min-w-0 flex-col gap-4">
      <section data-review="citations">
        <h3 :class="heading">Citations · {{ plan.citekeys.length }} {{ plan.citekeys.length === 1 ? "citekey" : "citekeys" }}, all in your corpus</h3>
        <ul class="flex flex-col gap-1 rounded-md border p-2">
          <li v-for="key in plan.citekeys" :key="key.citekey" data-citekey-row>
            <code>{{ key.citekey }}</code> <span :class="[key.reopened ? 'text-rejected-foreground' : 'text-muted-foreground']">{{ key.reopened ? "rejected in the target: its row is removed, and the " : "" }}{{ EVIDENCE[key.evidence] }}</span>
            <span v-if="reopened.get(key.citekey)" class="text-muted-foreground block text-xs">The target's reason: {{ reopened.get(key.citekey)!.reasons.join("; ") }} (logged in revisions.md)</span>
          </li>
        </ul>
      </section>
      <section data-review="writes">
        <h3 :class="heading">Dossier writes in {{ nameOf(plan.target) }}{{ plan.kind === "move" ? ` and ${nameOf(plan.source)}` : "" }}</h3>
        <ul class="flex flex-col gap-0.5 rounded-md border p-2">
          <li v-for="write in dossier" :key="write.path"><span class="break-all">{{ write.path.replace(/^content\/dossiers\//, "") }}</span> <span class="text-muted-foreground">{{ WRITES[write.action] }}</span></li>
          <li v-if="plan.glossary.length" data-glossary>Glossary terms: <span v-for="term in plan.glossary" :key="term" class="me-2">✓ {{ term }}</span></li>
          <li v-if="plan.outline.length">outline.md entries: {{ plan.outline.join(", ") }}</li>
          <li class="text-muted-foreground text-xs">{{ plan.kind === "move" ? "Both drafts are snapshotted first, with their figures and dossiers" : "The target is snapshotted first, with its figures and dossier" }}. Not optional.</li>
        </ul>
      </section>
      <section data-review="checks">
        <h3 :class="heading">Checks · on the composed text, before any write</h3>
        <ul class="flex flex-col gap-0.5 rounded-md border p-2">
          <li class="text-kept-foreground">✓ The citation check passes: {{ plan.citations }} {{ plan.citations === 1 ? "citation" : "citations" }}</li>
          <li v-for="warning in plan.warnings" :key="warning" data-warning class="text-rejected-foreground">! {{ warning }}</li>
        </ul>
      </section>
      <CarryBook v-for="panel in plan.books" :key="panel.book" :panel="panel" :busy="busy" @spec="(add) => emit('spec', add)" @go="emit('go')" />
    </div>
  </div>
</template>
