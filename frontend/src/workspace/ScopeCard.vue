<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { changedOnDisk, confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { cardPath } from "@/profiles/views";
import { useProfileStore } from "@/stores/profile";

const props = defineProps<{ draft: string; entry: StepsEntry; dirty: boolean }>();
const emit = defineEmits<{ moved: [] }>();
const profile = useProfileStore();
void profile.load();

// Empty is No card. The choice from the press until its write ends, then the one written until the steps are read again.
const picked = ref<string | null>(null);
const written = ref<string | null>(null);
const problem = ref<string | null>(null);
const shown = computed(() => picked.value ?? written.value ?? props.entry.card ?? "");
const known = computed(() => props.entry.known_words);
const opens = computed(() => profile.cards?.some((one) => one.name === props.entry.card));

watch(() => props.entry, () => ([picked.value, written.value] = [null, null]));

async function change(event: Event): Promise<void> {
  const name = (event.target as HTMLSelectElement).value;
  [picked.value, problem.value] = [name, null];
  try {
    if (await confirmThen("/api/draft/dossier/set-card", { draft: props.draft, card: name || null }, { action: "Set the card", open: false })) {
      written.value = name;
      emit("moved");
    }
  } catch (error) {
    problem.value = writeProblem(error);
    if (changedOnDisk(error)) emit("moved");
  }
  picked.value = null;
}
</script>

<template>
  <div data-scope-card class="mt-1 flex flex-wrap items-center gap-2 text-sm">
    <label class="flex min-w-0 items-center gap-2">
      <span class="shrink-0">Reader card</span>
      <select data-scope-card-pick :value="shown" :disabled="dirty" :aria-describedby="dirty ? 'card-waits' : undefined" class="border-input bg-background h-9 min-w-0 rounded-md border px-2 disabled:opacity-50" @change="change">
        <option value="">No card</option>
        <option v-for="one in profile.choices(entry.card ?? '')" :key="one.name" :value="one.name" :disabled="one.disabled">{{ one.label }}</option>
      </select>
    </label>
    <RouterLink v-if="opens" :to="cardPath(entry.card!)" class="inline-flex items-center underline underline-offset-2">Open the card ▸</RouterLink>
    <span v-if="dirty" id="card-waits" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</span>
    <p v-if="known" data-known-words class="text-muted-foreground basis-full text-xs">{{ known === 1 ? "1 word" : `${known} words` }} marked as known</p>
    <p v-if="problem ?? profile.problem" role="alert" class="text-destructive">{{ problem ?? profile.problem }}</p>
  </div>
</template>
