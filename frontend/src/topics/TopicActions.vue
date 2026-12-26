<script setup lang="ts">
import { nextTick, ref } from "vue";

import { Button } from "@/components/ui/button";
import { useOtherView } from "@/corpus/shown";
import { useLayoutStore } from "@/stores/layout";
import { type Section, useTopicsStore } from "@/stores/topics";

const SECTIONS: readonly { id: Section; name: string }[] = [
  { id: "papers", name: "Show papers" },
  { id: "around", name: "Look around" },
];

const props = defineProps<{ label: string }>();
const topics = useTopicsStore();
const layout = useLayoutStore();
const other = useOtherView();
const bar = ref<HTMLElement | null>(null);

// The list opens above what was scrolled to, so the popup goes back to its top.
async function toggle(id: Section): Promise<void> {
  topics.section = topics.section === id ? null : id;
  await nextTick();
  if (topics.section !== null) bar.value!.closest("[data-popup-body]")!.scrollTop = 0;
}

function leave(): void {
  topics.section = null;
  void other.value!.open(props.label);
}
</script>

<template>
  <!-- In a popup at half the height, a window under 700px high leaves the list too little beside the buttons. -->
  <div ref="bar" data-topic-actions :class="['bg-background -top-1 z-10 -mx-2 flex flex-wrap px-2 py-1', layout.tier === 'narrow' ? 'gap-1 *:px-2' : 'gap-1.5', layout.tier === 'wide' ? 'sticky' : '[@media(min-height:700px)]:sticky']">
    <Button
      v-for="section in SECTIONS"
      :key="section.id"
      size="sm"
      :variant="topics.section === section.id ? 'default' : 'outline'"
      :aria-expanded="topics.section === section.id"
      :aria-controls="`topic-${section.id}`"
      @click="toggle(section.id)"
    >{{ section.name }}</Button>
    <Button v-if="other" size="sm" variant="outline" @click="leave">{{ other.name }}</Button>
  </div>
</template>
