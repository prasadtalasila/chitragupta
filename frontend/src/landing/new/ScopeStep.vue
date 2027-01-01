<script setup lang="ts">
import { computed } from "vue";

import { LANGUAGES, OTHER } from "@/lib/languages";
import { useProfileStore } from "@/stores/profile";

import { useForm } from "./useForm";

const form = useForm();
const profile = useProfileStore();
void profile.load();

const hint = computed(() => {
  if (form.card === "") return "With no card, the draft is written as it is today.";
  return profile.lost(form.card) ? "Choose another card, or No card." : "The agent writes for this reader: it uses the terms they know and explains the others.";
});
</script>

<template>
  <div class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <label class="flex flex-col gap-1 text-sm">
        Reader card
        <select v-model="form.card" data-new-draft-card aria-describedby="new-draft-card-hint" class="border-input bg-background h-9 w-full rounded-md border px-2">
          <option value="">No card</option>
          <option v-for="one in profile.choices(form.card)" :key="one.name" :value="one.name" :disabled="one.disabled">{{ one.label }}</option>
        </select>
      </label>
      <p id="new-draft-card-hint" class="text-muted-foreground text-xs">{{ hint }}</p>
      <p v-if="profile.problem" data-card-problem role="alert" class="text-destructive text-xs">{{ profile.problem }}</p>
    </div>
    <label class="flex flex-col gap-1 text-sm">
      Who is the reader?
      <textarea v-model="form.reader" data-reader-words rows="3" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Covers
      <textarea v-model="form.covers" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Does not cover
      <textarea v-model="form.doesNotCover" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Language
      <select v-model="form.language" data-new-draft-language class="border-input bg-background h-9 w-full rounded-md border px-2">
        <option value="">Settle later</option>
        <option v-for="one in LANGUAGES" :key="one.tag" :value="one.tag">{{ one.label }}</option>
        <option :value="OTHER">{{ OTHER }}</option>
      </select>
    </label>
    <label v-if="form.language === OTHER" class="flex flex-col gap-1 text-sm">
      Language tag, such as de-DE
      <input v-model="form.otherLanguage" data-new-draft-tag type="text" class="border-input bg-background h-9 rounded-md border px-2">
    </label>
  </div>
</template>
