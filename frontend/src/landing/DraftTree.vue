<script setup lang="ts">
import { ChevronRight, Folder } from "lucide-vue-next";
import { TreeItem, TreeRoot } from "reka-ui";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { BookEntry } from "@/api/generated/draft/spec/status";
import { cn } from "@/lib/utils";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";
import { useStatusStore } from "@/stores/status";

import { ageOf } from "./age";
import DraftActions from "./DraftActions.vue";
import { buildTree, holding, initialExpanded, type TreeNode } from "./tree";

const props = defineProps<{ entries: readonly DossierEntry[]; books?: readonly BookEntry[]; label: string; open?: string; reveal?: readonly string[] }>();
const emit = defineEmits<{ open: [draft: string, title: string] }>();

const layout = useLayoutStore();
const landing = useLandingStore();
const status = useStatusStore();
const router = useRouter();
const sheet = ref<DossierEntry | null>(null);
const sheetOpen = ref(false);
// Joined on the draft's path: a dossier the drift check found off its corpus.
const drifted = computed(() => new Set((status.drift ?? []).filter((found) => found.corpus_available && !found.clean).map((found) => found.draft)));

function reviewsOf(draft: string): number | null {
  return landing.reviews === null ? null : (landing.reviews[draft]?.reports ?? 0);
}

function staleOf(draft: string): number | null {
  return landing.reviews === null ? null : (landing.reviews[draft]?.stale ?? 0);
}

// The one report a link to the reviews is about: the only stale one, or the only one filed where none is.
function reportOf(draft: string): string | undefined {
  const found = landing.reviews?.[draft];
  const kinds = found?.stale ? found.stale_kinds : found?.filed_kinds;
  return kinds?.length === 1 ? kinds[0] : undefined;
}
const narrow = computed(() => layout.tier === "narrow");
const tree = computed(() => buildTree(props.entries, props.books));
const expanded = ref<string[]>([]);

let seeded = false;
// Seeded once, when the tree first has groups: a reload does not undo a person's own folding.
watch(
  tree,
  (now) => {
    if (seeded || !now.length) return;
    seeded = true;
    expanded.value = initialExpanded(now, narrow.value, props.open);
  },
  { immediate: true },
);

watch(
  () => props.open,
  (genre) => {
    if (genre) expanded.value = initialExpanded(tree.value, narrow.value, genre);
  },
);

// Once for each list of drafts given, so that a later reload leaves a group the person folds.
watch(
  () => props.reveal,
  (paths) => {
    if (paths) expanded.value = [...new Set([...expanded.value, ...holding(tree.value, paths)])];
  },
  { immediate: true },
);

function keyOf(node: { key: string }): string {
  return node.key;
}

function childrenOf(node: TreeNode): TreeNode[] | undefined {
  return node.children;
}

function toggle(key: string): void {
  expanded.value = expanded.value.includes(key) ? expanded.value.filter((found) => found !== key) : [...expanded.value, key];
}

function activate(event: CustomEvent<{ originalEvent: Event }>, node: TreeNode): void {
  event.preventDefault();
  if (node.children) {
    if (event.detail.originalEvent instanceof KeyboardEvent) toggle(node.key);
  } else if (node.kind === "book") void router.push(`/book/${node.book}`);
  else if (narrow.value) {
    sheet.value = node.entry!;
    sheetOpen.value = true;
  } else emit("open", node.draft!, node.label);
}

function secondary(node: TreeNode): string | null {
  if (node.kind === "draft") return `${node.file} · ${ageOf(node.modified as string | null)}`;
  return node.kind === "book" ? node.state! : null;
}
</script>

<template>
  <TreeRoot
    v-slot="{ flattenItems }"
    v-model:expanded="expanded"
    :items="tree"
    :get-key="keyOf"
    :get-children="childrenOf"
    :aria-label="label"
    class="flex flex-col text-sm"
  >
    <TreeItem
      v-for="item in flattenItems"
      :key="item._id"
      v-slot="{ isExpanded }"
      v-bind="item.bind"
      :title="item.value.draft ?? item.value.book"
      :data-kind="item.value.kind"
      :class="cn(
        'hover:bg-accent focus-visible:ring-ring data-[selected]:bg-accent flex cursor-default items-center gap-1.5 rounded-sm py-1 pe-2 outline-none focus-visible:ring-2',
        narrow && 'min-h-11',
      )"
      :style="{ paddingInlineStart: `${0.25 + (item.level - 1) * 1}rem` }"
      @select="activate($event, item.value)"
    >
      <ChevronRight
        v-if="item.hasChildren"
        aria-hidden="true"
        :class="cn('text-muted-foreground size-3.5 shrink-0 motion-safe:transition-transform', isExpanded && 'rotate-90')"
      />
      <Folder v-if="item.value.kind === 'folder'" aria-hidden="true" class="text-muted-foreground size-3.5 shrink-0" />
      <span class="flex min-w-0 flex-col">
        <span data-part="label" :class="cn(narrow ? 'line-clamp-2' : 'truncate', item.value.kind !== 'folder' && 'font-medium')">{{ item.value.label }}</span>
        <span v-if="!narrow && secondary(item.value)" class="text-muted-foreground truncate text-xs">{{ secondary(item.value) }}</span>
      </span>
      <span v-if="item.value.count !== undefined" class="bg-muted text-muted-foreground ms-1 rounded-full px-1.5 text-xs">{{ item.value.count }}</span>
      <DraftActions
        v-if="item.value.entry && !narrow"
        :entry="item.value.entry"
        :drifted="drifted.has(item.value.draft!)"
        :reviews="reviewsOf(item.value.draft!)"
        :report="reportOf(item.value.draft!)"
        :stale="staleOf(item.value.draft!)"
        mode="menu"
      />
    </TreeItem>
  </TreeRoot>
  <DraftActions v-if="sheet" v-model:open="sheetOpen" :entry="sheet" :drifted="drifted.has(sheet.draft!)" :reviews="reviewsOf(sheet.draft!)" :report="reportOf(sheet.draft!)" :stale="staleOf(sheet.draft!)" mode="sheet" />
</template>
