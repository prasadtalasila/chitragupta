<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { api, bus, discard } from "./bus";
defineProps<{ row: any }>();
</script>
<template>
  <div class="flex flex-col gap-1.5">
    <p v-if="bus.accepted.includes(row.id)" class="text-muted-foreground">accepted, save to keep</p>
    <template v-else>
      <template v-if="row.c.kind === 'rewrite'">
        <p class="text-muted-foreground font-medium">Now</p>
        <blockquote class="border-foreground/30 border-s-2 ps-2">{{ row.c.quote }}</blockquote>
        <p class="text-muted-foreground font-medium">Suggested</p>
        <blockquote class="border-primary border-s-2 ps-2">{{ row.c.text }}</blockquote>
      </template>
      <template v-else>
        <p>{{ row.c.text }}</p>
        <blockquote class="text-muted-foreground border-foreground/30 border-s-2 ps-2 italic">“{{ row.c.quote }}”</blockquote>
      </template>
      <p v-for="one in row.c.warnings" :key="one" class="bg-accent rounded px-1.5 py-1">⚠ {{ one }}</p>
      <div class="flex flex-wrap gap-1.5">
        <Button v-if="row.c.kind === 'rewrite'" size="xs" @click="api.accept(row.c)">Accept</Button>
        <Button size="xs" variant="outline" @click="api.edit(row.c)">Edit here</Button>
        <Button size="xs" variant="outline" @click="discard(row.id)">Discard</Button>
      </div>
    </template>
  </div>
</template>
