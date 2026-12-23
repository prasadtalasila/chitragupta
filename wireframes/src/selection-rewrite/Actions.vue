<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { bus } from "./bus";
defineProps<{ dock?: boolean }>();
</script>
<template>
  <div v-if="bus.dirty" class="px-1 py-0.5 text-xs">Save first: the agent reads the saved file</div>
  <div v-else-if="bus.sel?.block" data-blocked class="flex items-center gap-2 px-1 py-0.5 text-xs"><span aria-hidden="true">⚠</span><span>{{ bus.sel.block }}</span></div>
  <div v-else class="flex flex-wrap items-center gap-1">
    <Button v-for="one in bus.actions.slice(0, 3)" :key="one.name" :size="dock ? 'sm' : 'xs'" :variant="dock ? 'secondary' : 'outline'">{{ one.name }}</Button>
    <Button v-if="bus.actions.length > 3" :size="dock ? 'sm' : 'xs'" :variant="dock ? 'secondary' : 'outline'" data-more>My actions ▾</Button>
    <Button :size="dock ? 'sm' : 'xs'" :variant="dock ? 'secondary' : 'outline'" data-own>Ask for…</Button>
    <Button :size="dock ? 'sm' : 'xs'" :variant="dock ? 'secondary' : 'ghost'" title="Edit actions" aria-label="Edit actions">✎</Button>
  </div>
</template>
