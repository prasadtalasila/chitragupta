<script setup lang="ts">
import type { Preset } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { useCitationsStore } from "@/stores/citations";

defineProps<{ presets: readonly Preset[] }>();
const citations = useCitationsStore();

function asked({ filters, sort, desc }: Pick<Preset, "filters" | "desc"> & { sort: string | null }): string {
  return JSON.stringify([[...filters].sort(), sort, desc]);
}

function pressed(preset: Preset): boolean {
  return !citations.settings.find && asked(citations.settings) === asked(preset);
}

function press(preset: Preset): void {
  if (pressed(preset)) citations.clearFilters();
  else citations.applyPreset(preset.name);
}
</script>

<template>
  <div v-if="presets.length" role="group" aria-label="Show" class="flex flex-wrap items-center gap-2">
    <span class="text-muted-foreground text-xs" aria-hidden="true">Show</span>
    <Button v-for="preset in presets" :key="preset.name" variant="outline" size="sm" :class="pressed(preset) ? 'bg-accent font-semibold' : ''" :aria-pressed="pressed(preset)" @click="press(preset)">{{ preset.label }}</Button>
  </div>
</template>
