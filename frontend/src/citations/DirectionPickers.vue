<script setup lang="ts">
import { ref, watch } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { useCitationsStore } from "@/stores/citations";

import type { Side } from "./query";

const SIDES = [
  { side: "cited-by", label: "Cited by", least: "minCitedBy" },
  { side: "cites", label: "Cites", least: "minCites" },
] as const;

const citations = useCitationsStore();
const refused = ref(false);
watch(() => citations.settings.direction, () => (refused.value = false));

const shown = (side: Side) => citations.settings.direction === "both" || citations.settings.direction === side;

function toggle(side: Side): void {
  refused.value = !citations.setDirection(side, !shown(side));
}

function least(key: "minCitedBy" | "minCites", event: Event): void {
  const input = event.target as HTMLInputElement;
  const count = Math.max(1, Math.round(input.valueAsNumber) || 1);
  citations.settings[key] = count;
  // The same number again changes nothing the box would follow.
  input.value = String(count);
}
</script>

<template>
  <div role="group" aria-label="Which papers around your choice" class="flex flex-wrap items-center gap-x-3 gap-y-2">
    <span v-for="{ side, label, least: key } in SIDES" :key="side" class="flex items-center gap-1.5">
      <ToggleButton :pressed="shown(side)" @click="toggle(side)">{{ label }}</ToggleButton>
      <label class="text-muted-foreground flex items-center gap-1 text-xs">
        links ≥
        <input
          type="number"
          min="1"
          step="1"
          :aria-label="`${label}: fewest links`"
          :value="citations.settings[key]"
          :disabled="!shown(side)"
          class="border-input bg-background text-foreground h-8 w-14 rounded-md border px-2 text-sm disabled:opacity-50"
          @change="least(key, $event)"
        >
      </label>
    </span>
    <p v-if="refused" role="status" class="text-muted-foreground text-xs">One of the two stays on.</p>
  </div>
</template>
