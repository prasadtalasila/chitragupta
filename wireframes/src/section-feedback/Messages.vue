<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { bus, discard } from "./bus";
</script>
<template>
  <div v-if="bus.comments.length" class="flex items-center gap-2">
    <span class="text-muted-foreground">Feedback is not saved; a reload clears it.</span>
    <Button size="xs" variant="outline" class="ms-auto" data-discard-all @click="discard(null)">Discard all</Button>
  </div>
</template>
