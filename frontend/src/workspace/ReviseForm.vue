<script setup lang="ts">
import { ref } from "vue";

import { skillFor } from "@/agent/skill";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";

const props = defineProps<{ draft: string }>();
const emit = defineEmits<{ done: [] }>();
const fill = useFillPrompt();
const words = ref("");
const reach = ref<"draft-reviser" | "corpus-reviser">("draft-reviser");

const REACHES = [
  { skill: "draft-reviser", label: "Only what this change needs", hint: "Uses the saved evidence. Uses draft-reviser." },
  { skill: "corpus-reviser", label: "Re-check against the whole corpus", hint: "Searches every sub-theme again and costs much more. Uses corpus-reviser." },
] as const;

function add(): void {
  const far = reach.value === "corpus-reviser" ? " Re-check the entire draft against the whole corpus." : "";
  emit("done");
  void fill(`Revise ${props.draft} with the ${skillFor(reach.value)} skill.${far}\nChange: ${words.value.trim()}`, "Request added to the prompt");
}
</script>

<template>
  <form data-revise-form class="flex flex-col gap-3" @submit.prevent="add">
    <p class="font-semibold">Revise this draft</p>
    <label class="flex flex-col gap-1">
      <span class="text-xs font-medium">What should change?</span>
      <textarea v-model="words" rows="3" data-revise-words class="border-input bg-background resize-y rounded-md border p-2" />
    </label>
    <fieldset class="flex flex-col gap-2">
      <legend class="mb-1 text-xs font-medium">How far should it look?</legend>
      <label v-for="each in REACHES" :key="each.skill" class="flex items-start gap-2">
        <input v-model="reach" type="radio" name="revise-reach" :value="each.skill" class="mt-1">
        <span class="flex flex-col">{{ each.label }}<span class="text-muted-foreground text-xs">{{ each.hint }}</span></span>
      </label>
    </fieldset>
    <div class="flex items-center gap-2">
      <p class="text-muted-foreground me-auto text-xs">You can edit the request before you send it.</p>
      <Button type="submit" size="sm" data-revise-add :disabled="!words.trim()">Add to prompt</Button>
    </div>
  </form>
</template>
