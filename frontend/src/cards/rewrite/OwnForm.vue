<script setup lang="ts">
import { computed, nextTick, ref } from "vue";

import { Button } from "@/components/ui/button";

import { MAX_INSTRUCTION, MAX_NAME, takenBy } from "./limits";
import { useRewriteStore } from "./store";

// `run` and `own` answer whether the server accepted the request.
const props = defineProps<{ count: number; blocked: string | null; refused: string | null; run: (id: string) => Promise<boolean>; own: (words: string) => Promise<boolean> }>();
const emit = defineEmits<{ cancel: [] }>();
const store = useRewriteStore();
const box = ref<HTMLTextAreaElement | null>(null);
const keep = ref(false);
const name = ref("");
const busy = ref(false);
const unsaved = ref<string | null>(null);
// Saved by an earlier Send whose request was refused, with the words it was saved with.
const saved = ref<{ id: string; label: string; words: string } | null>(null);

const taken = computed(() => (keep.value && store.named(name.value) ? takenBy(name.value) : null));
const problem = computed(() => props.blocked ?? unsaved.value ?? props.refused);
const ready = computed(() => Boolean(store.words.trim()) && !props.blocked && !busy.value && (!keep.value || (Boolean(name.value.trim()) && !taken.value)));

async function save(): Promise<boolean> {
  unsaved.value = await store.save(name.value, store.words);
  if (unsaved.value !== null) return false;
  const { id, label } = store.named(name.value)!;
  saved.value = { id, label, words: store.words };
  keep.value = false;
  return true;
}

async function send(): Promise<void> {
  if (!ready.value) return;
  busy.value = true;
  if ((!keep.value || (await save())) && (await (saved.value?.words === store.words ? props.run(saved.value.id) : props.own(store.words)))) store.words = "";
  busy.value = false;
  await nextTick();
  box.value?.focus();
}
</script>

<template>
  <form class="flex flex-col gap-2" @submit.prevent="send">
    <p class="font-semibold">Rewrite {{ count }} selected {{ count === 1 ? "word" : "words" }}</p>
    <textarea ref="box" v-model="store.words" rows="3" :maxlength="MAX_INSTRUCTION" data-own-words aria-label="What should change?" class="border-input bg-background w-full resize-y rounded-md border p-2" />
    <label class="flex items-center gap-2 text-xs"><input v-model="keep" type="checkbox" data-own-keep> Save as my action</label>
    <label v-if="keep" class="flex flex-col gap-1 text-xs font-medium">
      Name
      <input v-model="name" :maxlength="MAX_NAME" data-action-name autocomplete="off" class="border-input bg-background rounded-md border px-2 py-1 text-sm font-normal">
    </label>
    <p v-if="taken ?? problem" role="alert" class="text-destructive text-xs">{{ taken ?? problem }}</p>
    <p v-if="saved" role="status" class="text-muted-foreground text-xs">Saved as “{{ saved.label }}”.</p>
    <div class="flex items-center gap-2">
      <Button type="submit" size="sm" :disabled="!ready">Send to agent</Button>
      <Button type="button" size="sm" variant="outline" @click="emit('cancel')">Cancel</Button>
    </div>
  </form>
</template>
