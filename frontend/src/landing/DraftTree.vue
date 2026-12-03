<script setup lang="ts">
import { ChevronRight, Folder } from "lucide-vue-next";
import { TreeItem, TreeRoot } from "reka-ui";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { BookEntry } from "@/api/generated/draft/spec/status";
import { cn } from "@/lib/utils";
import { useLayoutStore } from "@/stores/layout";

import { ageOf } from "./age";
import { buildTree, initialExpanded, type TreeNode } from "./tree";

const props = defineProps<{ entries: readonly DossierEntry[]; books?: readonly BookEntry[]; mode: "open" | "choose"; chosen?: string | null; label: string }>();
const emit = defineEmits<{ open: [draft: string, title: string]; choose: [draft: string] }>();

const layout = useLayoutStore();
const router = useRouter();
const narrow = computed(() => layout.tier === "narrow");
const tree = computed(() => buildTree(props.entries, props.mode === "open" ? props.books : []));
const expanded = ref<string[]>([]);
const chosenNode = computed(() => (props.chosen ? ({ key: `draft:${props.chosen}` } as TreeNode) : undefined));

let seeded = false;
// Seeded once, when the tree first has groups: a reload does not undo a person's own folding.
watch(
  tree,
  (now) => {
    if (seeded || !now.length) return;
    seeded = true;
    expanded.value = initialExpanded(now, narrow.value);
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
  else if (props.mode === "open") emit("open", node.draft!, node.label);
  else emit("choose", node.draft!);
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
    :model-value="chosenNode"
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
        <span data-part="label" :class="cn('truncate', item.value.kind !== 'folder' && 'font-medium')">{{ item.value.label }}</span>
        <span v-if="!narrow && secondary(item.value)" class="text-muted-foreground truncate text-xs">{{ secondary(item.value) }}</span>
      </span>
      <span v-if="item.value.count !== undefined" class="bg-muted text-muted-foreground ms-1 rounded-full px-1.5 text-xs">{{ item.value.count }}</span>
    </TreeItem>
  </TreeRoot>
</template>
