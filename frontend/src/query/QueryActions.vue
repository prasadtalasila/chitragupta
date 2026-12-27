<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useQueryStore } from "@/stores/query";
import { useQueryKeepStore } from "@/stores/queryKeep";
import { useQuerySummaryStore } from "@/stores/querySummary";

import SendDialog from "./SendDialog.vue";
import SummaryLength from "./SummaryLength.vue";
import { parseQueryUrl, toQueryUrl } from "./url";
import { counted, pickable } from "./words";

const query = useQueryStore();
const summary = useQuerySummaryStore();
const keep = useQueryKeepStore();
const route = useRoute();
const router = useRouter();
const line = computed(() => (query.ticked.size ? `${counted(query.ticked.size, "passage")} ticked` : "Tick passages to send them"));
// Off until a passage is ticked; with none that can be, the query goes alone.
const sends = computed(() => query.ticked.size > 0 || !pickable(query.result!.papers));
const sending = ref(false);

// The address names the file, so a reload shows it and the next save updates it.
async function save(): Promise<void> {
  if (!(await keep.save())) return;
  const url = parseQueryUrl(route.query);
  await router.replace({ path: route.path, query: { ...route.query, ...toQueryUrl({ ...url, saved: null }), saved: query.held?.id } });
}
</script>

<template>
  <div class="flex flex-col gap-1">
    <div data-query-actions class="bg-muted/50 flex flex-wrap items-center gap-2 rounded-md px-3 py-2">
      <p data-query-ticked class="me-auto" aria-live="polite">{{ line }}</p>
      <Button size="sm" variant="outline" :aria-disabled="summary.saved || undefined" @click="save">{{ summary.saved ? "Saved ✓" : "Save" }}</Button>
      <Button size="sm" variant="outline" @click="keep.copy()">{{ query.copied ? "Copied ✓" : "Copy" }}</Button>
      <Button size="sm" variant="outline" :aria-disabled="!sends || undefined" class="aria-disabled:opacity-50" @click="sending = sends">Send to section…</Button>
      <SummaryLength />
      <!-- aria-disabled, not disabled: focus stays on the button while the agent works. -->
      <Button
        size="sm"
        :aria-disabled="summary.cannotAsk !== null || undefined"
        :aria-describedby="summary.cannotAsk === null ? undefined : 'query-cannot-ask'"
        class="aria-disabled:opacity-50"
        @click="summary.summarise()"
      >Summarise with agent</Button>
    </div>
    <p v-if="summary.cannotAsk !== null" id="query-cannot-ask" class="text-muted-foreground text-xs">{{ summary.cannotAsk }}</p>
    <p v-if="query.notice !== null" data-query-notice role="alert">{{ query.notice }}</p>
    <SendDialog v-if="sending" @close="sending = false" />
  </div>
</template>
