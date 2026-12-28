<script setup lang="ts">
import { computed, ref } from "vue";

import { getOutput } from "@/api/outputs";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { nameOf, save } from "@/outputs/files";

// `makes`: the report has no PDF of its own, and a run can make it. `blocked`: why none can now.
const props = defineProps<{ name: string; files: Readonly<Record<string, string>>; makes: boolean; making: boolean; blocked?: string | null }>();
const emit = defineEmits<{ make: []; failed: [error: unknown] }>();
const open = ref(false);
const FORMATS = { pdf: "PDF", md: "Markdown", tex: "LaTeX", json: "JSON" } as const;
const offered = computed(() => Object.entries(FORMATS).filter(([format]) => props.files[format]));

function make(): void {
  open.value = false;
  emit("make");
}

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
  <Popover :open="open" @update:open="open = $event && !making">
    <PopoverTrigger as-child>
      <Button data-check-download size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="making || undefined">
        <template v-if="making">Making the PDF…</template>
        <template v-else>Download <span aria-hidden="true">▾</span></template>
      </Button>
    </PopoverTrigger>
    <PopoverContent align="start" class="flex w-40 flex-col gap-0.5 p-1" :aria-label="`Download the ${name} report`">
      <Button v-if="makes" variant="ghost" size="sm" class="justify-start" data-download="make" :disabled="Boolean(blocked)" :aria-describedby="blocked ? 'no-pdf-now' : undefined" @click="make">Make the PDF</Button>
      <p v-if="makes && blocked" id="no-pdf-now" class="text-muted-foreground px-3 pb-1 text-xs">{{ blocked }}</p>
      <Button v-for="[format, words] in offered" :key="format" variant="ghost" size="sm" class="justify-start" :data-download="format" @click="download(format)">{{ words }}</Button>
    </PopoverContent>
  </Popover>
</template>
