<script setup lang="ts">
import { computed, inject } from "vue";

import CopyCard from "@/profiles/CopyCard.vue";

import { READER } from "./context";
import type { Left } from "./left";

const reader = inject(READER)!;
const terms = (left: Left) => left.terms.map((term) => `“${term}”`).join(" and ");
const them = (left: Left) => (left.terms.length > 1 ? "them" : "it");
const says = (left: Left) =>
  left.moved
    ? `${reader.title(left.from)} was copied as ${left.to} and this draft's findings moved to it, but ${terms(left)} ${left.terms.length > 1 ? "were" : "was"} not marked as known: ${left.says}`
    : `${reader.title(left.from)} was copied as ${left.to}, but this draft's findings were not moved to it: ${left.says}`;
const waiting = computed(() => (reader.doing ? [] : reader.left));
const sample = computed(() => reader.copying && reader.title(reader.copying.card));
</script>

<template>
  <div v-if="reader.unread || reader.trouble || reader.doing || reader.done || waiting.length" data-reader-messages class="flex flex-col gap-1 wrap-anywhere">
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
      <button v-if="reader.reversible(reader.done)" type="button" class="shrink-0 underline underline-offset-2" @click="reader.undo(reader.done!)">Undo</button>
    </p>
    <p v-for="left in waiting" :key="left.from" data-reader-left class="text-destructive">
      <span role="alert">{{ says(left) }}</span> ·
      <button type="button" class="underline underline-offset-2" @click="reader.carryOn(left)">{{ left.moved ? `Mark ${them(left)} as known` : "Move the findings" }}</button> ·
      <button type="button" class="underline underline-offset-2" @click="reader.leave(left)">Leave it</button>
    </p>
  </div>
  <CopyCard v-if="reader.copying" v-model:open="reader.asking" :name="reader.copying.card" :title="sample!" @copied="reader.copied">
    <p data-copy-why class="text-sm">{{ sample }} is a sample, which cannot be changed. This draft's findings for it move to your copy; those of other drafts stay with the sample.</p>
  </CopyCard>
</template>
