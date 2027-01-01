<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { cardPath } from "@/profiles/views";
import { useProfileStore } from "@/stores/profile";

import { useScopeChoice } from "./useScopeChoice";

const props = defineProps<{ draft: string; entry: StepsEntry; dirty: boolean }>();
const emit = defineEmits<{ moved: [] }>();
const profile = useProfileStore();
void profile.load();

// Empty is No card.
const { shown, problem, change } = useScopeChoice({
  entry: () => props.entry,
  recorded: (entry) => entry.card ?? "",
  write: async (name) => ((await confirmThen("/api/draft/dossier/set-card", { draft: props.draft, card: name || null }, { action: "Set the card", open: false })) ? name : null),
  moved: () => emit("moved"),
});
const known = computed(() => props.entry.known_words);
const opens = computed(() => profile.cards?.some((one) => one.name === props.entry.card));
</script>

<template>
  <div data-scope-card class="flex min-w-0 flex-col gap-1 text-sm">
    <div class="flex flex-wrap items-center gap-2">
      <label class="flex min-w-0 items-center gap-2">
        <span class="shrink-0">Reader card</span>
        <select data-scope-card-pick :value="shown" :disabled="dirty" :aria-describedby="dirty ? 'card-waits' : undefined" class="border-input bg-background h-9 min-w-0 rounded-md border px-2 disabled:opacity-50" @change="change">
          <option value="">No card</option>
          <option v-for="one in profile.choices(entry.card ?? '')" :key="one.name" :value="one.name" :disabled="one.disabled">{{ one.label }}</option>
        </select>
      </label>
      <RouterLink v-if="opens" :to="cardPath(entry.card!)" class="inline-flex items-center underline underline-offset-2">Open the card ▸</RouterLink>
    </div>
    <span v-if="dirty" id="card-waits" class="text-muted-foreground w-0 min-w-full text-xs">{{ SAVE_FIRST }}</span>
    <p v-if="known" data-known-words class="text-muted-foreground w-0 min-w-full text-xs">{{ known === 1 ? "1 word" : `${known} words` }} marked as known</p>
    <p v-if="problem ?? profile.problem" role="alert" class="text-destructive w-0 min-w-full">{{ problem ?? profile.problem }}</p>
  </div>
</template>
