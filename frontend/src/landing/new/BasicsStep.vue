<script setup lang="ts">
import type { Genre } from "../genres";
import { useForm } from "./useForm";

const form = useForm();
defineProps<{ genre: Genre }>();
const emit = defineEmits<{ typedFile: [] }>();
</script>

<template>
  <div class="flex flex-col gap-3">
    <label class="flex flex-col gap-1 text-sm">
      Title
      <input v-model="form.title" type="text" class="border-input bg-background h-9 rounded-md border px-2">
    </label>
    <label class="flex flex-col gap-1 text-sm">
      What is it about?
      <textarea v-model="form.topic" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      File
      <input v-model="form.file" type="text" aria-describedby="new-draft-hint" class="border-input bg-background h-9 rounded-md border px-2 font-mono text-xs" @input="emit('typedFile')">
    </label>
    <p id="new-draft-hint" class="text-muted-foreground text-xs">
      A draft that may gain figures is best in its own directory, such as content/drafts/topic/{{ genre.id }}{{ genre.suffix }}.
    </p>
    <fieldset v-if="genre.skeleton" data-write-first class="flex flex-col gap-2 text-sm">
      <legend class="mb-1">What should the agent write first?</legend>
      <label class="flex items-center gap-2"><input v-model="form.skeleton" type="radio" name="write-first" :value="false">The full draft</label>
      <label class="flex items-start gap-2">
        <input v-model="form.skeleton" type="radio" name="write-first" :value="true" class="mt-1">
        <span class="flex flex-col">A skeleton<span class="text-muted-foreground text-xs">One point and one cited sentence per paragraph. You cut and reorder the points, then ask for the full draft.</span></span>
      </label>
    </fieldset>
  </div>
</template>
