<script setup lang="ts">
import { useForm } from "./useForm";

const form = useForm();
</script>

<template>
  <div class="flex flex-col gap-3">
    <label class="flex flex-col gap-1 text-sm">
      Reader
      <input v-model="form.reader" type="text" class="border-input bg-background h-9 rounded-md border px-2">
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
      <input v-model="form.language" type="text" placeholder="Leave empty to settle later" class="border-input bg-background h-9 rounded-md border px-2">
    </label>
  </div>
</template>
