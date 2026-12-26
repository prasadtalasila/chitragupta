<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useLayoutStore } from "@/stores/layout";
import { useTopicsStore } from "@/stores/topics";

const topics = useTopicsStore();
const layout = useLayoutStore();
const count = computed(() => topics.graph.value!.topics.length);
// The thumb moves freely; the cut is asked for once, on release.
const held = ref(topics.settings.groups);
watch(
  () => topics.settings.groups,
  (groups) => (held.value = groups),
);
const reached = computed(() => topics.cut.value?.reached ?? null);
const said = computed(() => (reached.value !== null && reached.value !== held.value ? `${held.value} (the tree gives ${reached.value})` : String(held.value)));

// The stored merge tree as written, closest first; a row naming a topic the Nodes choice hid is left out.
const merges = computed(() => {
  const graph = topics.graph.value!;
  const shown = new Set(graph.topics.map((topic) => topic.label));
  const stored = new Map(graph.hierarchy.map((merge) => [merge.id, merge]));
  const drawn = (end: string) => shown.has(end) || stored.has(end);
  // A known topic label is always a leaf, whatever it looks like.
  function side(end: string): string {
    let at = end;
    while (!shown.has(at) && stored.has(at)) at = stored.get(at)!.a;
    return at === end ? end : `the group of ${at}`;
  }
  return graph.hierarchy
    .filter((merge) => drawn(merge.a) && drawn(merge.b))
    .sort((one, other) => one.distance - other.distance)
    .map((merge) => ({ id: merge.id, a: side(merge.a), b: side(merge.b), distance: merge.distance }));
});

// Every merge at or under the core's threshold is applied: the cut stands after the last of them.
const cutAfter = computed(() => {
  const cut = topics.cut.value;
  return cut === null || topics.cut.state !== "ready" ? null : merges.value.filter((merge) => merge.distance <= cut.threshold).length;
});
const cutSaid = computed(() => `Cut here: ${reached.value} ${reached.value === 1 ? "group" : "groups"}`);

function moved(event: Event): void {
  held.value = Number((event.target as HTMLInputElement).value);
}
</script>

<template>
  <Popover>
    <PopoverTrigger as-child>
      <Button variant="outline" size="sm" data-picker="Groups">Groups: {{ said }}<ChevronDown aria-hidden="true" /></Button>
    </PopoverTrigger>
    <PopoverContent align="start" :collision-padding="8" class="flex max-h-(--reka-popover-content-available-height) w-80 max-w-[calc(100vw-1rem)] flex-col gap-2 p-2">
      <div class="flex items-center gap-2">
        <label for="topic-groups" class="text-xs font-semibold">Groups</label>
        <input
          id="topic-groups"
          type="range"
          min="1"
          :max="Math.max(count, held)"
          step="1"
          :value="held"
          :class="['min-w-0 flex-1', layout.tier === 'narrow' && 'h-11']"
          @input="moved"
          @change="topics.setGroups(held)"
        >
      </div>
      <p v-if="!merges.length" data-no-merges class="text-muted-foreground text-xs">No merge is stored for these topics.</p>
      <ol v-else data-hierarchy tabindex="0" aria-label="Merge hierarchy, closest first" class="flex max-h-64 min-h-0 flex-col gap-1 overflow-y-auto text-xs">
        <template v-for="(merge, index) in merges" :key="merge.id">
          <li v-if="index === cutAfter" data-cut class="text-primary border-y py-1 font-semibold">{{ cutSaid }}</li>
          <li>{{ merge.a }} + {{ merge.b }} <span class="text-muted-foreground">at {{ merge.distance.toFixed(2) }}</span></li>
        </template>
        <li v-if="cutAfter === merges.length" data-cut class="text-primary border-y py-1 font-semibold">{{ cutSaid }}</li>
      </ol>
    </PopoverContent>
  </Popover>
</template>
