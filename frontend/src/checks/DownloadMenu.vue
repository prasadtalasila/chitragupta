<script setup lang="ts">
import { computed, ref } from "vue";

import { getOutput } from "@/api/outputs";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { nameOf, save } from "@/outputs/files";

const props = defineProps<{ name: string; files: Readonly<Record<string, string>> }>();
const emit = defineEmits<{ failed: [error: unknown] }>();
const open = ref(false);
const FORMATS = { pdf: "PDF", md: "Markdown", tex: "LaTeX", json: "JSON" } as const;
const offered = computed(() => Object.entries(FORMATS).filter(([format]) => props.files[format]));

async function download(format: string): Promise<void> {
  open.value = false;
  const path = props.files[format]!;
  try {
    save(await getOutput(path), nameOf(path), document, URL);
  } catch (error) {
    emit("failed", error);
  }
}
</script>

<template>
  <Popover v-model:open="open">
    <PopoverTrigger as-child>
      <Button data-check-download size="sm" variant="outline">Download <span aria-hidden="true">▾</span></Button>
    </PopoverTrigger>
    <PopoverContent align="start" class="flex w-40 flex-col gap-0.5 p-1" :aria-label="`Download the ${name} report`">
      <Button v-for="[format, words] in offered" :key="format" variant="ghost" size="sm" class="justify-start" :data-download="format" @click="download(format)">{{ words }}</Button>
    </PopoverContent>
  </Popover>
</template>
