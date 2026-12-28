<script setup lang="ts">
import { Button } from "@/components/ui/button";

const reason = defineModel<string>({ required: true });
// `waits`: the id of the line that says why Dismiss is off.
defineProps<{ busy: boolean; waits?: string }>();
const emit = defineEmits<{ dismiss: []; cancel: [] }>();
</script>

<template>
  <input v-model="reason" aria-label="Reason, optional" placeholder="Reason, optional" class="mb-1.5 w-full rounded-md border px-1.5 py-0.5" />
  <div class="flex flex-wrap items-center gap-1.5">
    <Button size="xs" :disabled="busy" :aria-describedby="busy ? waits : undefined" @click="emit('dismiss')">Dismiss</Button>
    <Button size="xs" variant="outline" @click="emit('cancel')">Cancel</Button>
    <span class="text-muted-foreground">kept in dossier; returns if this sentence changes</span>
  </div>
</template>
