<script setup lang="ts">
import { computed, nextTick, ref } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";

import { MAX_INSTRUCTION, MAX_NAME, takenBy } from "./limits";
import { useRewriteStore } from "./store";

// `start`: the action to open on, else the first.
const props = defineProps<{ start: string | null }>();
const store = useRewriteStore();
const list = ref<HTMLElement | null>(null);
// The action on the right; none is a new one.
const chosen = ref<string | null>(null);
const name = ref("");
const instruction = ref("");
const busy = ref(false);
const refused = ref<string | null>(null);
const said = ref("");

const row = computed(() => store.rows.find((one) => one.id === chosen.value));
const holder = computed(() => store.named(name.value));
const own = computed(() => row.value !== undefined && holder.value?.id === row.value.id);
const taken = computed(() => (holder.value && !own.value ? takenBy(name.value) : null));
const filled = computed(() => Boolean(name.value.trim() && instruction.value.trim()) && !busy.value);
const canSave = computed(() => filled.value && (row.value ? own.value && instruction.value.trim() !== row.value.instruction : !taken.value));
const canAdd = computed(() => filled.value && !holder.value);
const problem = computed(() => refused.value ?? taken.value ?? store.problem);

function pick(id: string | null): void {
  chosen.value = id;
  name.value = row.value?.label ?? "";
  instruction.value = row.value?.instruction ?? "";
  refused.value = null;
  said.value = "";
}

// `next`: the action to show once the list has changed. Words typed since the press stay. A button that goes or is
// disabled would drop the focus.
async function change(request: Promise<string | null>, done: string, next: () => string | null): Promise<void> {
  const [called, words] = [name.value, instruction.value];
  busy.value = true;
  try {
    refused.value = await request;
    if (refused.value !== null) return;
    if (name.value === called && instruction.value === words) pick(next());
    else chosen.value = next();
    said.value = done;
  } finally {
    busy.value = false;
    await nextTick();
    list.value?.querySelector<HTMLElement>('[aria-pressed="true"]')?.focus();
  }
}

function add(): void {
  const called = name.value;
  void change(store.save(called, instruction.value), "Saved.", () => store.named(called)!.id);
}

function save(): void {
  if (canSave.value) add();
}

pick(props.start ?? store.rows[0]?.id ?? null);
</script>

<template>
  <form class="flex flex-col gap-2" @submit.prevent="save">
    <p class="font-semibold">Edit actions</p>
    <div class="flex flex-col gap-3 sm:flex-row">
      <div ref="list" role="group" aria-label="Actions" class="flex shrink-0 flex-row flex-wrap items-start gap-1 text-xs sm:w-40 sm:flex-col sm:border-e sm:pe-2">
        <button
          v-for="one in store.rows"
          :key="one.id"
          type="button"
          :disabled="busy"
          :aria-pressed="one.id === chosen"
          :class="['hover:bg-accent max-w-full truncate rounded-md px-2 py-1.5 text-start sm:w-full', one.id === chosen && 'bg-accent']"
          @click="pick(one.id)"
        >
          {{ one.label }}
        </button>
        <ToggleButton type="button" size="xs" class="sm:mx-2 sm:mt-1" :disabled="busy" :pressed="chosen === null" @click="pick(null)">+ New action</ToggleButton>
      </div>
      <div class="flex min-w-0 flex-1 flex-col gap-2">
        <label class="flex flex-col gap-1 text-xs">
          Name
          <input v-model="name" :maxlength="MAX_NAME" :disabled="busy" data-action-name autocomplete="off" class="border-input bg-background rounded-md border px-2 py-1 text-sm">
        </label>
        <label class="flex flex-col gap-1 text-xs">
          Instruction
          <textarea v-model="instruction" rows="4" :maxlength="MAX_INSTRUCTION" :disabled="busy" data-action-instruction class="border-input bg-background resize-y rounded-md border p-2 text-sm" />
        </label>
        <p class="text-muted-foreground text-xs">{{ row?.changed ? "Changed from the built-in. " : "" }}The agent still keeps every citation, whatever the instruction says.</p>
        <p v-if="problem" role="alert" class="text-destructive text-xs">{{ problem }}</p>
        <p role="status" class="text-muted-foreground text-xs empty:hidden">{{ said }}</p>
        <div class="flex flex-wrap gap-2">
          <Button type="submit" size="sm" :disabled="!canSave">Save</Button>
          <Button v-if="row" type="button" size="sm" variant="outline" :disabled="!canAdd" title="Saves the instruction under the new name" @click="add">Save as new</Button>
          <Button v-if="row?.changed" type="button" size="sm" variant="outline" :disabled="busy" @click="change(store.remove(row.id), 'Restored.', () => chosen)">Restore built-in</Button>
          <Button v-if="row && !row.built_in" type="button" size="sm" variant="outline" :disabled="busy" @click="change(store.remove(row.id), 'Deleted.', () => store.rows[0]!.id)">Delete</Button>
        </div>
      </div>
    </div>
  </form>
</template>
