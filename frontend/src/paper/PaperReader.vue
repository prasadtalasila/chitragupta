<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import { Button } from "@/components/ui/button";
import { useAskAgent } from "@/composables/useAskAgent";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useConnectionStore } from "@/stores/connection";
import { isStale, readerView, usePaperStore } from "@/stores/paper";

import { countOf } from "./labels";
import PassageFeed from "./PassageFeed.vue";

const props = defineProps<{ citekey: string }>();
const emit = defineEmits<{ loaded: [payload: PaperPayload] }>();
const paper = usePaperStore();
const connection = useConnectionStore();
const entry = computed(() => paper.entries[props.citekey]);
const view = computed(() => readerView(entry.value));
const payload = computed(() => entry.value?.payload ?? null);
const stale = computed(() => isStale(entry.value, connection.link));
const feed = ref<InstanceType<typeof PassageFeed> | null>(null);
// Read only while a paper is ready; one loaded again may hold fewer passages than the one selected before.
const selected = computed<number | null>(() => {
  const index = paper.selected[props.citekey];
  return index !== undefined && index < payload.value!.passages.length ? index : null;
});
const ask = useAskAgent();

watch(() => props.citekey, (citekey) => void paper.open(citekey), { immediate: true });
onBeforeUnmount(() => paper.close(props.citekey));
watch(payload, (found) => found && emit("loaded", found), { immediate: true });
// No timer of its own: a paper that could not load is asked for again when the server answers.
watch(
  () => connection.link,
  (link) => {
    if (link === "connected" && entry.value?.state === "offline") void paper.retry(props.citekey);
  },
);

defineExpose({
  focusPassage: (index: number) => feed.value?.focusPassage(index),
  scrollToPassage: (index: number) => feed.value?.scrollToPassage(index),
});
</script>

<template>
  <div class="flex h-full min-h-0 flex-col" :aria-busy="view === 'loading' || undefined">
    <header class="mb-2 flex shrink-0 items-start gap-2">
      <slot name="start" />
      <div class="min-w-0 flex-1">
        <h3 class="text-base font-semibold">{{ payload?.title ?? payload?.citekey ?? citekey }}</h3>
        <p class="text-muted-foreground text-xs">
          {{ payload ? `${payload.citekey} · ${countOf(payload)}` : citekey }}
        </p>
      </div>
      <template v-if="view === 'ready'">
        <Button v-if="selected !== null" variant="outline" size="sm" @click="ask(payload!, selected)">Ask agent</Button>
        <UnavailableButton v-else why="Select a passage first">Ask agent</UnavailableButton>
      </template>
      <slot name="end" />
    </header>
    <div role="status" class="shrink-0">
      <p v-if="stale" class="mb-2 rounded-md border p-2">
        The server is not answering; this text was loaded earlier.
      </p>
      <p v-if="view === 'loading'">Loading the paper…</p>
      <template v-else-if="view === 'empty'">
        <p>No passages to show for {{ citekey }}.</p>
        <p class="text-muted-foreground">{{ payload?.reason }}</p>
      </template>
      <p v-else-if="view === 'error'">{{ entry?.problem }}</p>
      <p v-else-if="view === 'offline'">The paper cannot load while the server is not answering.</p>
    </div>
    <Button
      v-if="view === 'error' || view === 'offline'"
      variant="outline"
      size="sm"
      class="mt-2 self-start"
      @click="paper.retry(citekey)"
    >
      Try again
    </Button>
    <PassageFeed
      v-if="view === 'ready'"
      :key="citekey"
      ref="feed"
      :citekey="citekey"
      :payload="payload!"
      @ask="(index) => ask(payload!, index)"
    />
  </div>
</template>
