<script setup lang="ts">
import { Ellipsis } from "lucide-vue-next";
import { ref } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export type MenuItem = "rendered" | "edit" | "changes" | "contract" | "gate" | "agenda" | "render" | "copy" | "dossier";

const ITEMS: readonly { id: MenuItem; label: string }[] = [
  { id: "rendered", label: "Open rendered" },
  { id: "edit", label: "Edit the draft ▸" },
  { id: "changes", label: "Changes since the last snapshot ▸" },
  { id: "contract", label: "Unit contract" },
  { id: "gate", label: "Check citations" },
  { id: "agenda", label: "Show agenda" },
  { id: "render", label: "Render this chapter ▸" },
  { id: "copy", label: "Copy section to another draft… ▸" },
  { id: "dossier", label: "Dossier ▸" },
];

defineProps<{ name: string; written: boolean }>();
const emit = defineEmits<{ pick: [item: MenuItem] }>();
const open = ref(false);
// An unwritten chapter has no draft to render, gate or show.
const NEEDS_DRAFT: readonly MenuItem[] = ["rendered", "edit", "changes", "gate", "agenda", "render", "copy"];

function pick(item: MenuItem): void {
  open.value = false;
  emit("pick", item);
}
</script>

<template>
  <Popover v-model:open="open">
    <PopoverTrigger as-child>
      <Button variant="ghost" size="sm" class="min-h-11 min-w-11" :aria-label="`More for ${name}`" data-chapter-more><Ellipsis aria-hidden="true" /></Button>
    </PopoverTrigger>
    <PopoverContent align="end" class="flex w-64 flex-col gap-0.5 p-1" :aria-label="`${name}, more`">
      <template v-for="item in ITEMS" :key="item.id">
        <Button v-if="written || !NEEDS_DRAFT.includes(item.id)" variant="ghost" size="sm" class="min-h-11 justify-start" :data-item="item.id" @click="pick(item.id)">{{ item.label }}</Button>
      </template>
    </PopoverContent>
  </Popover>
</template>
