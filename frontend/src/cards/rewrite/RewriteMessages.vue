<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { REWRITE } from "./context";

const rewrite = inject(REWRITE)!;
</script>

<template>
  <div v-if="rewrite.problem" data-rewrite-problem class="flex items-center gap-2">
    <p role="alert" class="text-destructive">{{ rewrite.problem }}</p>
    <Button size="xs" variant="outline" class="ms-auto" @click="rewrite.place()">Try again</Button>
  </div>
  <p v-if="rewrite.rows().length" class="text-muted-foreground">Rewrites are not saved; a reload clears them.</p>
</template>
