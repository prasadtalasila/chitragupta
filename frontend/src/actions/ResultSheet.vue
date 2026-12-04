<script setup lang="ts">
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import OutputFiles from "@/outputs/OutputFiles.vue";

import type { Result } from "./lines";

const open = defineModel<boolean>("open", { required: true });
defineProps<{ result: Result | null }>();
</script>

<template>
  <Sheet v-model:open="open">
    <SheetContent side="right" class="overflow-y-auto p-4">
      <SheetTitle>{{ result?.title }}</SheetTitle>
      <SheetDescription class="sr-only">What the core answered.</SheetDescription>
      <slot>
        <p v-if="result?.problem" role="alert" class="text-sm">{{ result.problem }}</p>
        <template v-else>
          <ul class="flex flex-col gap-1 text-sm">
            <li v-for="(line, index) in result?.lines" :key="index" class="break-words">{{ line }}</li>
          </ul>
          <OutputFiles v-if="result?.files?.length" :files="result.files" class="mt-3" />
        </template>
      </slot>
    </SheetContent>
  </Sheet>
</template>
