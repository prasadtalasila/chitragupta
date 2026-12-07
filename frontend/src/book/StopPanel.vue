<script setup lang="ts">
import { computed } from "vue";

import type { PipelineStop, SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import ActionsBar from "@/actions/ActionsBar.vue";
import type { ActionId } from "@/actions/actions";
import RunsView from "@/runs/RunsView.vue";
import { useBookStore } from "@/stores/book";

import { STOP_MARKS } from "./marks";
import { BOOK_ROWS } from "./rows";

const props = defineProps<{ pipeline: SpecPipelinePayload; stop: PipelineStop; busy: Partial<Record<ActionId, boolean>> }>();
const emit = defineEmits<{ run: [id: ActionId] }>();
const books = useBookStore();
// Gate reads `book.tex`, which exists only once the book is assembled.
const off = computed<ActionId[]>(() => (props.stop.id === "assemble" && !["assembled", "stale"].includes(props.stop.state) ? ["gate"] : []));
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <h3 class="font-semibold">{{ stop.label }} <span class="text-muted-foreground text-xs">({{ STOP_MARKS[stop.state].words }})</span></h3>
    <p v-if="stop.id === 'signoff_2'">Not recorded.</p>
    <p v-if="stop.detail" data-detail class="whitespace-pre-line">{{ stop.detail }}</p>
    <template v-if="stop.id === 'spec' && pipeline.spec">
      <p>{{ pipeline.spec.title }}</p>
      <p>{{ Object.entries(pipeline.spec.breakdown).map(([kind, count]) => `${count} ${kind}`).join(", ") }}</p>
    </template>
    <template v-if="stop.id === 'signoff_1' && pipeline.spec?.chapters">
      <p v-if="pipeline.spec.chapters.moved.length">Chapters changed: {{ pipeline.spec.chapters.moved.join(", ") }}</p>
      <p v-if="pipeline.spec.chapters.gone.length">No longer in the outline: {{ pipeline.spec.chapters.gone.join(", ") }}</p>
    </template>
    <ul v-if="stop.id === 'chapters' && pipeline.units" class="flex flex-col gap-1">
      <li v-for="row in pipeline.units.units" :key="row.id">{{ row.title }}: {{ row.state }} · {{ row.fingerprint }}</li>
    </ul>
    <ActionsBar :where="stop.id" :busy="busy" :off="off" @run="(id) => emit('run', id)" />
    <RunsView v-if="BOOK_ROWS[stop.id]" :key="stop.id" :runs="BOOK_ROWS[stop.id]!" :fixed="{ book: pipeline.book }" :title="stop.label" @wrote="books.refresh(pipeline.book)" />
  </div>
</template>
