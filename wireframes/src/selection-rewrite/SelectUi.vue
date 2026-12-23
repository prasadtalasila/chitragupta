<script setup lang="ts">
import { computed } from "vue";
import { bus } from "./bus";
import Actions from "./Actions.vue"; import Form from "./Form.vue";
// Over the text, just above the selection, or below it when there is no room above.
const at = computed(() => {
  const box = bus.sel!.box, wide = Math.min(bus.form === "edit" ? 560 : bus.form ? 340 : 430, innerWidth - 24);
  const x = Math.max(12, Math.min(box.left, innerWidth - wide - 12));
  const dock = bus.mode === "dock" && document.querySelector("[data-selection-bar]")?.getBoundingClientRect();
  if (dock) return { left: `${Math.max(12, dock.left + 24)}px`, width: `${wide}px`, bottom: `${innerHeight - dock.top + 8}px` };
  const pos = bus.form ? { top: `${box.bottom + 8}px` } : { top: `${box.y - 8}px`, transform: "translateY(-100%)" };
  return { left: `${x}px`, maxWidth: `${wide}px`, ...(bus.form ? { width: `${wide}px` } : {}), ...pos };
});
</script>
<template>
  <Teleport to="body">
    <div v-if="bus.sel && (bus.mode === 'float' || bus.form)" data-select-ui role="toolbar" aria-label="Rewrite the selection" :class="['bg-background text-foreground fixed z-50 rounded-md border shadow-md', bus.form ? 'p-3' : 'p-1']" :style="at">
      <Form v-if="bus.form" /><Actions v-else />
    </div>
  </Teleport>
</template>
