<script setup lang="ts">
import { nextTick, ref } from "vue";

import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { useShellStore } from "@/stores/shell";

// `onMade` is a prop, not an emit: Vue drops an emit once the person has left the step, and the write may end after that.
const props = defineProps<{ folder: string; layouts: readonly string[]; onMade?: () => Promise<void> }>();
const open = ref(false);
const name = ref("");
const layout = ref(props.layouts[0]);
const problem = ref("");
const root = ref<HTMLElement | null>(null);

async function focusOn(selector: string): Promise<void> {
  await nextTick();
  root.value?.querySelector<HTMLElement>(selector)?.focus();
}

async function toggle(): Promise<void> {
  open.value = !open.value;
  if (open.value) await focusOn("input");
}

async function draw(): Promise<void> {
  problem.value = "";
  try {
    const body = { figures_dir: props.folder, name: name.value.trim(), layout: layout.value! };
    if (!(await confirmThen("/api/figure/new", body, { action: "Draw the figure", open: false }))) return;
  } catch (error) {
    problem.value = writeProblem(error);
    return;
  }
  useShellStore().said = "Done: New figure";
  [open.value, name.value] = [false, ""];
  await props.onMade?.();
  await focusOn("button");
}
</script>

<template>
  <div ref="root" class="flex flex-col items-start gap-3">
    <Button size="sm" :aria-expanded="open" @click="toggle">New figure…</Button>
    <form v-if="open" data-new-figure class="flex w-full max-w-md flex-col gap-3 rounded-md border p-3" @submit.prevent="name.trim() && draw()">
      <label class="flex flex-col gap-1 font-medium">
        Name
        <input v-model="name" name="name" autocomplete="off" aria-describedby="figure-name-help" class="border-input bg-background h-9 rounded-md border px-2 font-normal">
      </label>
      <p id="figure-name-help" class="text-muted-foreground text-xs">One word for its file, such as flow.</p>
      <label class="flex flex-col gap-1 font-medium">
        Layout
        <select v-model="layout" name="layout" class="border-input bg-background h-9 rounded-md border px-2 font-normal">
          <option v-for="each in layouts" :key="each" :value="each">{{ each }}</option>
        </select>
      </label>
      <div class="flex flex-wrap items-center gap-2">
        <Button type="submit" size="sm" :disabled="!name.trim()" :aria-describedby="name.trim() ? undefined : 'figure-name-needed'">Draw it…</Button>
        <span v-if="!name.trim()" id="figure-name-needed" class="text-muted-foreground text-xs">Give it a name first.</span>
      </div>
      <p v-if="problem" role="alert" class="text-destructive break-words whitespace-pre-line">{{ problem }}</p>
    </form>
  </div>
</template>
