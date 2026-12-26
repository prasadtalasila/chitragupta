<script setup lang="ts">
import { ref } from "vue";

import { undoCarry } from "@/api/carry";
import type { Carried } from "@/api/generated/api/carried";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { useCarryStore } from "@/stores/carry";
import { useConsoleStore } from "@/stores/console";

import BookLeft from "./BookLeft.vue";
import { nameOf, summary, undoneText } from "./labels";
import { placementNotes } from "./unplaced";

const props = defineProps<{ result: Carried; blocked: string | null }>();
const emit = defineEmits<{ undone: []; changes: [] }>();
const carry = useCarryStore();
const problem = ref("");
const busy = ref(false);
// What an Undo overwrote or left to place: the banner stays to say so until it is closed.
const left = ref<readonly string[]>([]);

// A person's click: no CLI verb undoes a carry, so the console names the webapp's own act.
async function undo(): Promise<void> {
  busy.value = true;
  problem.value = "";
  try {
    const done = await undoCarry(props.result.target, props.result.carry!);
    useConsoleStore().webapp("undo carry", undoneText(done));
    left.value = placementNotes("Undone", done);
    if (!left.value.length) carry.undone(props.result.target, props.result.carry!);
    emit("undone");
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}

function close(): void {
  if (left.value.length) carry.undone(props.result.target, props.result.carry!);
  else carry.close();
}
</script>

<template>
  <section data-carry-banner aria-label="Carried" class="border-kept-foreground bg-kept/40 flex shrink-0 flex-col gap-2 rounded-md border p-3 text-sm">
    <div class="flex flex-wrap items-start gap-2">
      <p class="min-w-0 flex-1" role="status">
        <b>{{ result.kind === "move" ? "Moved" : "Copied" }} {{ result.selection.kind === "section" ? `“${result.selection.value}”` : `lines ${result.selection.start}–${result.selection.end}` }} from {{ nameOf(result.source) }}.</b> <span class="block text-xs">{{ summary(result) }}</span>
        <span v-if="result.agent_bound" class="block text-xs">The agent bound to this draft has not been told.</span>
      </p>
      <Button v-if="!left.length" size="sm" variant="outline" data-carry-undo :disabled="busy || blocked !== null" :title="blocked ?? undefined" :aria-describedby="blocked ? 'carry-undo-blocked' : undefined" @click="undo">Undo</Button>
      <Button size="sm" variant="outline" data-carry-changes @click="emit('changes')">View changes</Button>
      <Button size="sm" variant="ghost" data-carry-close @click="close">Close</Button>
    </div>
    <p v-for="note in left.length ? left : placementNotes('Carried', result)" :key="note" data-carry-note class="text-rejected-foreground text-xs">{{ note }}</p>
    <p v-if="blocked" id="carry-undo-blocked" data-undo-blocked class="text-xs">{{ blocked }}</p>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <fieldset v-if="result.left_for_you.length" data-left-for-you class="bg-background rounded-md border p-2">
      <legend class="px-1 font-semibold">Left for you · {{ result.left_for_you.length }} {{ result.left_for_you.length === 1 ? "item" : "items" }}</legend>
      <label v-for="item in result.left_for_you" :key="item" class="flex items-start gap-2"><input type="checkbox" class="mt-1" />{{ item }}</label>
    </fieldset>
    <section v-for="panel in result.books.filter((found) => found.left.length)" :key="panel.book" data-book-left-for-you class="bg-background rounded-md border p-2">
      <h3 class="font-semibold">Left for you · Book {{ nameOf(panel.book) }}</h3>
      <BookLeft :book="panel.book" :left="panel.left" />
    </section>
  </section>
</template>
