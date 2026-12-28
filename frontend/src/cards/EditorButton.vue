<script setup lang="ts">
import { computed, inject, useId } from "vue";

import { Button } from "@/components/ui/button";
import { HELD_ID } from "@/workspace/hold";

import { CLOSED } from "./closed";

// A card's button whose work is in the editor. `over`: drawn in a dialog, which hides the page's line saying why it is off.
defineProps<{ size: "xs" | "sm"; over?: boolean }>();
const emit = defineEmits<{ press: [] }>();
const closed = inject(CLOSED, null);
const why = computed(() => closed?.value ?? null);
const said = useId();
</script>

<template>
  <span v-if="why && over" :id="said" data-closed class="text-muted-foreground me-auto text-xs">{{ why }}</span>
  <Button :size="size" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="why ? true : undefined" :aria-describedby="why ? (over ? said : HELD_ID) : undefined" @click="why || emit('press')"><slot /></Button>
</template>
