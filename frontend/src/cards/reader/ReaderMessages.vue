<script setup lang="ts">
import { inject } from "vue";

import { READER } from "./context";

const reader = inject(READER)!;
</script>

<template>
  <div v-if="reader.unread || reader.trouble || reader.doing || reader.done" data-reader-messages class="flex flex-col gap-1 wrap-anywhere">
    <p v-if="reader.unread" class="text-destructive">
      <span role="alert">{{ reader.unread }}</span> ·
      <button type="button" class="underline underline-offset-2" @click="reader.load()">Try again</button>
    </p>
    <p v-if="reader.trouble" class="text-destructive">
      <span role="alert">{{ reader.trouble }}</span> ·
      <button type="button" class="underline underline-offset-2" @click="reader.trouble = null">Dismiss</button>
    </p>
    <p v-if="reader.doing" role="status" data-reader-doing class="text-muted-foreground">{{ reader.doing }}</p>
    <p v-if="reader.done" role="status" data-reader-toast class="bg-accent flex items-center gap-2 rounded px-2 py-1">
      <span class="min-w-0">{{ reader.done.says }}</span>{{ " " }}
      <button type="button" class="shrink-0 underline underline-offset-2" @click="reader.undo(reader.done!)">Undo</button>
    </p>
  </div>
</template>
