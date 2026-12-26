<script setup lang="ts">
import { nextTick, ref } from "vue";

import { Button } from "@/components/ui/button";
import { useOtherView } from "@/corpus/shown";
import { useLayoutStore } from "@/stores/layout";

// `sections`: buttons that open a list in the popup, `open` being the id of the one open; `prefix` names the ids of the lists.
// `before` holds buttons that open no list.
const props = defineProps<{ label: string; sections: readonly { id: string; name: string }[]; open: string | null; prefix: string }>();
const emit = defineEmits<{ change: [id: string | null] }>();
const layout = useLayoutStore();
const other = useOtherView();
const bar = ref<HTMLElement | null>(null);

// The list opens above what was scrolled to, so the popup goes back to its top.
async function toggle(id: string): Promise<void> {
  emit("change", props.open === id ? null : id);
  await nextTick();
  if (props.open !== null) bar.value!.closest("[data-popup-body]")!.scrollTop = 0;
}

function leave(): void {
  emit("change", null);
  void other.value!.open(props.label);
}
</script>

<template>
  <!-- In a popup at half the height, a window under 700px high leaves the list too little beside the buttons. -->
  <div ref="bar" data-popup-actions :class="['bg-background -top-1 z-10 -mx-2 flex flex-wrap px-2 py-1', layout.tier === 'narrow' ? 'gap-1 *:px-2' : 'gap-1.5', layout.tier === 'wide' ? 'sticky' : '[@media(min-height:700px)]:sticky']">
    <slot name="before" />
    <Button
      v-for="section in sections"
      :key="section.id"
      size="sm"
      :variant="open === section.id ? 'default' : 'outline'"
      :aria-expanded="open === section.id"
      :aria-controls="`${prefix}-${section.id}`"
      @click="toggle(section.id)"
    >{{ section.name }}</Button>
    <Button v-if="other" size="sm" variant="outline" @click="leave">{{ other.name }}</Button>
  </div>
</template>
