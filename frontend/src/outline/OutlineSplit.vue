<script setup lang="ts">
import { computed, defineAsyncComponent, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import ToggleButton from "@/components/ToggleButton.vue";
import { useShellWidth } from "@/composables/useShellWidth";
import { PAPER_MIN } from "@/layout/tiers";
import { useLayoutStore } from "@/stores/layout";
import { useHold } from "@/workspace/hold";

import OutlinePane from "./OutlinePane.vue";
import OutlineViews from "./OutlineViews.vue";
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
const layout = useLayoutStore();
const hold = useHold(() => props.draft);
const root = ref<HTMLElement | null>(null);
const width = ref(Infinity);
const pane = ref<{ focus(): void } | null>(null);
const outlined = ref<InstanceType<typeof OutlinePane> | null>(null);

// The address says it, so a link and a reload keep it.
const open = computed(() => route.query.retrieval === "open");
// The pane's own width: two halves of the pane's minimum each, or one at a time, with Retrieval over the outline.
const measured = computed(() => root.value?.closest<HTMLElement>("[data-pane]") ?? root.value);
useShellWidth(measured, (found) => (width.value = found));
const one = computed(() => width.value < 2 * PAPER_MIN || layout.tier !== "wide");
const half = computed(() => open.value && !one.value);
const covered = computed(() => open.value && one.value);
// Once opened the pane is only hidden, so its search, its answers and its paper are there when it opens again.
const loaded = ref(open.value);
watch(open, (now) => (loaded.value ||= now));
const wanted = ref(false);

provide(OUTLINE, outline);

async function toggle(event: MouseEvent): Promise<void> {
  const opening = !open.value;
  (event.currentTarget as HTMLElement).focus();
  wanted.value = false;
  await router.replace({ path: route.path, query: { ...route.query, retrieval: opening ? "open" : undefined } });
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
  <div ref="root" class="flex h-full min-h-0 flex-col gap-2" data-outline-page :data-one="one || undefined">
    <div class="flex shrink-0 flex-wrap items-center gap-2">
      <OutlineViews v-if="!outline.absent.value && !covered" v-model="view" :half="half" :held="hold.held.value" sections-last @press="(next, event) => outlined!.press(next, event)" />
      <ToggleButton data-retrieval-toggle class="ms-auto" :pressed="open" @click="toggle">Retrieval</ToggleButton>
    </div>
    <div :class="['grid min-h-0 flex-1 gap-3', half ? 'grid-cols-2' : 'grid-cols-1']">
      <div v-show="!covered" data-outline-half class="flex min-h-0 min-w-0 flex-col">
        <OutlinePane ref="outlined" v-model:view="view" :outline="outline" :half="half" bare />
      </div>
      <div v-show="open" data-retrieval-half class="flex min-h-0 min-w-0 flex-col">
        <RetrievalPane v-if="loaded" ref="pane" :key="draft" :outline="outline" :entry="entry" :shown="open" @logged="emit('changed')" />
      </div>
    </div>
  </div>
</template>
