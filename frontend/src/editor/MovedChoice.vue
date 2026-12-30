<script setup lang="ts">
import { ref } from "vue";

import { Button } from "@/components/ui/button";

// What to do when a save was refused because the file changed on disk.
defineProps<{ mine: string; theirs: string }>();
const emit = defineEmits<{ discard: []; keep: [] }>();
const comparing = ref(false);
const replacing = ref(false);

function keep(): void {
  replacing.value = false;
  emit("keep");
}
</script>

<template>
  <div data-moved class="flex flex-wrap gap-2">
    <Button variant="outline" size="sm" @click="comparing = !comparing">Compare</Button>
    <Button variant="outline" size="sm" @click="emit('discard')">Discard mine</Button>
    <Button v-if="!replacing" variant="outline" size="sm" @click="replacing = true">Keep mine</Button>
    <template v-else>
      <span class="text-sm">This replaces the version on disk.</span>
      <Button size="sm" data-replace @click="keep">Replace it</Button>
      <Button variant="outline" size="sm" @click="replacing = false">Cancel</Button>
    </template>
  </div>
  <div v-if="comparing" class="grid grid-cols-2 gap-2 text-xs" aria-label="Compare">
    <pre tabindex="0" class="max-h-64 overflow-auto rounded-md border p-2 whitespace-pre-wrap" aria-label="Yours">{{ mine }}</pre>
    <pre tabindex="0" class="max-h-64 overflow-auto rounded-md border p-2 whitespace-pre-wrap" aria-label="On disk">{{ theirs }}</pre>
  </div>
</template>
