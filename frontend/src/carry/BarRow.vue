<script setup lang="ts">
import { computed, ref } from "vue";

import { Button } from "@/components/ui/button";
import type { MenuAction } from "@/workspace/moreActions";
import MoreMenu from "@/workspace/MoreMenu.vue";
import { useOneRow } from "@/workspace/useOneRow";

import type { BarTool } from "./barTools";

const GAP = 8;

// `tools`: in the order of use; what the row has no room for goes under ⋯, from the right. `pinned`: the bar spans the
// text; one beside a selection in Read view is as wide as what it holds, and wraps.
const props = defineProps<{ tools: BarTool[]; pinned: boolean; words?: string | null; blocks: string | null }>();
const bar = ref<HTMLElement | null>(null);
const items = ref<HTMLElement[]>([]);
const spare = ref<HTMLElement | null>(null);
const more = ref<InstanceType<typeof MoreMenu> | null>(null);

const counts = computed(() => [props.words, props.blocks].filter(Boolean).join(" "));
const { row, inMenu, measuring, roomy } = useOneRow(
  computed(() => props.tools),
  {
    bar,
    items,
    keyOf: (tool) => tool.id,
    forced: () => false,
    lost: () => (more.value ? more.value.focus() : items.value.at(-1)!.querySelector("button")!.focus()),
    gap: GAP,
    room: (shown) => (props.pinned ? shown.clientWidth : Infinity),
    spare: () => spare.value!.offsetWidth + GAP,
    also: () => counts.value,
  },
);
// The rewrite actions first, then a rule, then Copy and Move.
const rest = computed<MenuAction[]>(() => {
  const of = (group: BarTool["group"]) => inMenu.value.filter((tool) => tool.group === group);
  return [...of("rewrite").map((tool, at, all) => ({ ...tool, last: at === all.length - 1 })), ...of("carry")];
});
const first = computed(() => row.value.findIndex((tool) => tool.group === "carry"));
</script>

<template>
  <div ref="bar" data-bar-row :class="['relative flex w-full min-w-0 items-center gap-2', pinned ? 'justify-center' : 'flex-wrap']">
    <span ref="spare" data-bar-spare aria-hidden="true" class="invisible absolute flex gap-2 whitespace-nowrap"><span v-if="words">{{ words }}</span><span v-if="blocks">{{ blocks }}</span></span>
    <span v-if="words" data-rewrite-count :class="roomy ? 'shrink-0' : 'sr-only'">{{ words }}</span>
    <template v-for="(tool, at) in row" :key="tool.id">
      <span v-if="at > 0 && at === first" aria-hidden="true" class="bg-background/40 -mx-1 h-5 w-px shrink-0" />
      <span v-if="blocks && at === first" data-selection-count :class="roomy ? 'shrink-0' : 'sr-only'">{{ blocks }}</span>
      <span ref="items" :data-tool-id="tool.id" class="shrink-0">
        <Button
          size="sm"
          variant="secondary"
          v-bind="tool.attrs"
          :disabled="tool.disabled"
          :title="tool.title"
          :aria-describedby="tool.said"
          :aria-label="tool.named"
          :aria-haspopup="tool.expanded === undefined ? undefined : 'dialog'"
          :aria-expanded="tool.expanded"
          @click="tool.run!()"
        >{{ tool.short ?? tool.label }}</Button>
      </span>
    </template>
    <MoreMenu v-if="rest.length || measuring" ref="more" :actions="rest" variant="secondary" />
  </div>
</template>
