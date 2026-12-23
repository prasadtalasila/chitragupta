<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { FEEDBACK } from "./context";

const feedback = inject(FEEDBACK)!;
</script>

<template>
  <div v-if="feedback.problem" data-feedback-problem class="flex items-center gap-2">
    <p role="alert" class="text-destructive">{{ feedback.problem }}</p>
    <Button size="xs" variant="outline" class="ms-auto" @click="feedback.place()">Try again</Button>
  </div>
  <div v-if="feedback.rows().length" class="flex items-center gap-2">
    <span class="text-muted-foreground">Feedback is not saved; a reload clears it.</span>
    <Button size="xs" variant="outline" class="ms-auto" data-discard-all @click="feedback.discard(null)">Discard all</Button>
  </div>
</template>
