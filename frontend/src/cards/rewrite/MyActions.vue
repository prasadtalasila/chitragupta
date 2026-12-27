<script setup lang="ts">
import type { ActionRow } from "@/api/generated/draft/actions/list";
import { Button } from "@/components/ui/button";

defineProps<{ actions: ActionRow[] }>();
const emit = defineEmits<{ run: [id: string]; edit: [id: string | null] }>();
</script>

<template>
  <div class="flex flex-col">
    <p class="text-muted-foreground px-2 py-1 text-xs">My actions</p>
    <div v-for="row in actions" :key="row.id" class="flex items-start gap-1">
      <button type="button" class="group hover:bg-accent min-w-0 flex-1 rounded-md px-2 py-1.5 text-start" @click="emit('run', row.id)">
        <span class="block truncate">{{ row.label }}</span>{{ " " }}
        <span class="text-muted-foreground group-hover:text-accent-foreground block truncate text-xs">{{ row.instruction }}</span>
      </button>
      <Button size="icon-sm" variant="ghost" :aria-label="`Edit ${row.label}`" @click="emit('edit', row.id)">✎</Button>
    </div>
    <div class="mt-1 border-t px-2 pt-2"><Button size="xs" variant="outline" @click="emit('edit', null)">Edit actions…</Button></div>
  </div>
</template>
