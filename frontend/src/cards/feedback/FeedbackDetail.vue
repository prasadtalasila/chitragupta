<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { FEEDBACK, type FeedbackRow, MOVED } from "./context";

defineProps<{ row: FeedbackRow }>();
const feedback = inject(FEEDBACK)!;
</script>

<template>
  <p v-if="row.comment.accepted" data-accepted class="text-muted-foreground">accepted, save to keep</p>
  <div v-else class="flex flex-col gap-1.5">
    <template v-if="row.comment.kind === 'rewrite'">
      <p class="text-muted-foreground font-medium">Now</p>
      <blockquote class="border-foreground/30 border-s-2 ps-2 wrap-anywhere">{{ row.comment.quote }}</blockquote>
      <p class="text-muted-foreground font-medium">Suggested</p>
      <blockquote class="border-primary border-s-2 ps-2 wrap-anywhere">{{ row.comment.text }}</blockquote>
    </template>
    <template v-else>
      <p class="wrap-anywhere whitespace-pre-line">{{ row.comment.text }}</p>
      <blockquote class="text-muted-foreground border-foreground/30 border-s-2 ps-2 wrap-anywhere italic">“{{ row.comment.quote }}”</blockquote>
    </template>
    <p v-for="warning in row.comment.warnings" :key="warning" data-warning class="bg-accent rounded px-1.5 py-1 wrap-anywhere"><span aria-hidden="true">⚠ </span>{{ warning }}</p>
    <p v-if="row.edited" class="text-muted-foreground">edited; goes at the next save if the sentence changed</p>
    <div class="flex flex-wrap gap-1.5">
      <Button v-if="row.comment.kind === 'rewrite'" size="xs" :disabled="row.edited" @click="feedback.accept(row.comment)">Accept</Button>
      <Button size="xs" variant="outline" @click="feedback.editHere(row.comment)">Edit here</Button>
      <Button size="xs" variant="outline" @click="feedback.discard(row.id)">Discard</Button>
    </div>
    <p v-if="feedback.missed === row.id" role="alert" class="text-destructive">{{ MOVED }}</p>
  </div>
</template>
