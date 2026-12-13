<script setup lang="ts">
import { useForm } from "./useForm";

const form = useForm();
</script>

<template>
  <div class="flex flex-col gap-3">
    <label class="flex flex-col gap-1 text-sm">
      Condition
      <textarea v-model="form.condition" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Consequence
      <textarea v-model="form.consequence" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Question
      <textarea v-model="form.question" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Key terms, one per line
      <textarea v-model="form.keyTerms" rows="3" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      Objections, one per line as objection | section
      <textarea v-model="form.objections" rows="3" class="border-input bg-background rounded-md border px-2 py-1" />
    </label>
  </div>
</template>
