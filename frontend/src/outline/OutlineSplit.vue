<script setup lang="ts">
import { computed, defineAsyncComponent, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import ToggleButton from "@/components/ToggleButton.vue";

import OutlinePane from "./OutlinePane.vue";
import OutlineViews from "./OutlineViews.vue";
import SplitPane from "./SplitPane.vue";
import { OUTLINE, useOutline } from "./useOutline";
import type { View } from "./views";

// Loaded when Retrieval first opens, to keep it out of the initial JS.
const RetrievalPane = defineAsyncComponent(() => import("./RetrievalPane.vue"));

const props = defineProps<{ draft: string; entry: StepsEntry | null }>();
const emit = defineEmits<{ changed: [] }>();
const route = useRoute();
const router = useRouter();
const outline = useOutline(
  computed(() => props.draft),
  () => emit("changed"),
);
const view = ref<View>("sections");
const split = ref<InstanceType<typeof SplitPane> | null>(null);
const pane = ref<{ focus(): void } | null>(null);

// The address says it, so a link and a reload keep it. As two tabs, the one that shows is the same answer.
const open = computed(() => route.query.retrieval === "open");
const half = computed(() => open.value && split.value?.tabbed === false);
// Once opened the pane is only hidden, so its search, its answers and its paper are there when it opens again.
const loaded = ref(open.value);
watch(open, (now) => (loaded.value ||= now));
const wanted = ref(false);

provide(OUTLINE, outline);

async function show(now: boolean): Promise<void> {
  await router.replace({ path: route.path, query: { ...route.query, retrieval: now ? "open" : undefined } });
}

async function toggle(event: MouseEvent): Promise<void> {
  const opening = !open.value;
  (event.currentTarget as HTMLElement).focus();
  await show(opening);
  wanted.value = opening;
}

// The pane's chunk loads after the first press, so the focus waits for it.
watch(
  [pane, wanted],
  ([found, asked]) => {
    if (!found || !asked) return;
    wanted.value = false;
    found.focus();
  },
  { flush: "post" },
);
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-2">
    <div class="flex shrink-0 flex-wrap items-center gap-2">
      <OutlineViews v-if="!outline.absent.value && !(open && split?.tabbed)" v-model="view" :half="half" sections-last />
      <ToggleButton data-retrieval-toggle class="ms-auto" :pressed="open" @click="toggle">Retrieval</ToggleButton>
    </div>
    <SplitPane ref="split" :labels="['Outline', 'Retrieval']" :closed="!open" :tab="open ? 'second' : 'first'" class="min-h-0 flex-1" @update:tab="show($event === 'second')">
      <template #first>
        <OutlinePane v-model:view="view" :outline="outline" :half="half" bare />
      </template>
      <template #second>
        <RetrievalPane v-if="loaded" ref="pane" :key="draft" :outline="outline" :entry="entry" :shown="open" @logged="emit('changed')" />
      </template>
    </SplitPane>
  </div>
</template>
