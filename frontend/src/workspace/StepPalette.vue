<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { resolve } from "@/runs/runs";

import { CATALOGUE, GROUPS, MERGED, type Step } from "./catalogue";

const open = defineModel<boolean>("open", { required: true });
defineProps<{ ticked: readonly string[] }>();
const emit = defineEmits<{ tick: [id: string, on: boolean]; reset: [] }>();
const query = ref("");

watch(open, (now) => {
  if (now) query.value = "";
});

function matches(found: Step, words: string): boolean {
  const was = Object.entries(MERGED).flatMap(([id, merged]) => (merged.label && merged.opens.step === found.id ? [id, merged.label] : []));
  const said = [found.label, ...was, ...[...found.runs, ...(found.also ?? [])].map((run) => resolve(run).view.leaf)].join(" ").toLowerCase();
  return said.includes(words);
}

const groups = computed(() => {
  const words = query.value.trim().toLowerCase();
  return GROUPS.map((group) => ({ ...group, steps: CATALOGUE.filter((found) => found.group === group.id && matches(found, words)) })).filter((group) => group.steps.length);
});

function changed(id: string, event: Event): void {
  emit("tick", id, (event.target as HTMLInputElement).checked);
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent class="max-h-[85dvh] overflow-y-auto sm:max-w-xl" data-step-palette>
      <DialogHeader>
        <DialogTitle>Steps shown in this draft</DialogTitle>
        <DialogDescription>Tick a step to show it; untick it to hide it.</DialogDescription>
      </DialogHeader>
      <label class="flex flex-col gap-1 text-sm font-medium">
        Find a step or command
        <input v-model="query" type="search" class="border-input bg-background h-9 rounded-md border px-2 text-sm font-normal" data-palette-search>
      </label>
      <p v-if="!groups.length" role="status" class="text-sm">No step matches.</p>
      <fieldset v-for="group in groups" :key="group.id" :data-palette-group="group.id" class="flex flex-col gap-1">
        <legend class="text-muted-foreground text-xs font-semibold uppercase">{{ group.label }}</legend>
        <div class="grid grid-cols-1 gap-x-3 gap-y-1 sm:grid-cols-2">
          <label v-for="found in group.steps" :key="found.id" class="flex min-h-11 items-center gap-2 text-sm">
            <input type="checkbox" class="size-4" :data-tick="found.id" :checked="ticked.includes(found.id)" @change="changed(found.id, $event)">
            {{ found.label }}<span v-if="found.guided" class="text-muted-foreground text-xs">guided</span>
          </label>
        </div>
      </fieldset>
      <DialogFooter>
        <Button variant="outline" data-reset-guided @click="emit('reset')">Reset to guided</Button>
        <DialogClose as-child><Button data-palette-done>Done</Button></DialogClose>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
