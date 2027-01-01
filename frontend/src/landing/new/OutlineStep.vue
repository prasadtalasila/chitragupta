<script setup lang="ts">
import { Button } from "@/components/ui/button";

import type { Genre } from "../genres";
import { blankRow } from "./newDraft";
import { useForm } from "./useForm";
import StylePicker from "./StylePicker.vue";

const form = useForm();
defineProps<{ genre: Genre }>();

function add(): void {
  form.sections.push(blankRow());
}

function remove(index: number): void {
  form.sections.splice(index, 1);
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <p class="text-muted-foreground text-sm">Sections, and what each holds. Leave it empty to write the outline later.</p>
    <div class="relative max-sm:overflow-x-auto">
      <table class="w-full text-sm">
        <thead>
          <tr class="text-start">
            <th scope="col" class="text-start">Section</th>
            <th scope="col" class="text-start">Brief</th>
            <th scope="col" class="text-start">Claims</th>
            <th scope="col" class="text-start">Queries</th>
            <th scope="col"><span class="sr-only">Remove</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in form.sections" :key="index" class="align-top">
            <td><input v-model="row.heading" type="text" :aria-label="`Section ${index + 1}: heading`" class="border-input bg-background h-8 w-full rounded-md border px-1"></td>
            <td><textarea v-model="row.brief" rows="2" :aria-label="`Section ${index + 1}: brief`" class="border-input bg-background w-full rounded-md border px-1" /></td>
            <td><textarea v-model="row.claims" rows="2" :aria-label="`Section ${index + 1}: claims, one per line`" class="border-input bg-background w-full rounded-md border px-1" /></td>
            <td><textarea v-model="row.queries" rows="2" :aria-label="`Section ${index + 1}: queries, one per line`" class="border-input bg-background w-full rounded-md border px-1 font-mono text-xs" /></td>
            <td><Button type="button" variant="ghost" size="sm" :aria-label="`Remove section ${index + 1}`" @click="remove(index)">Remove</Button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <Button type="button" variant="outline" size="sm" class="self-start" @click="add">Add section</Button>
    <fieldset v-if="genre.style || genre.figures" class="flex flex-col gap-2 border-t pt-3">
      <legend class="text-muted-foreground text-xs uppercase">Options</legend>
      <label v-if="genre.style" class="flex items-center gap-2 text-sm">
        <input v-model="form.styleOn" type="checkbox">
        Learn the style from example papers
      </label>
      <StylePicker v-if="genre.style && form.styleOn" />
      <label v-if="genre.figures" class="flex items-center gap-2 text-sm">
        <input v-model="form.figures" type="checkbox">
        Figure conventions
      </label>
    </fieldset>
  </div>
</template>
