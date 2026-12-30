<script setup lang="ts">
import { onMounted, ref } from "vue";

import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";

import { newCardAsk } from "./ask";

const emit = defineEmits<{ close: [] }>();
const fill = useFillPrompt();
const reader = ref("");
const box = ref<HTMLTextAreaElement | null>(null);

onMounted(() => box.value!.focus());

function ask(): void {
  emit("close");
  void fill(newCardAsk(reader.value), "Request added to the prompt");
}
</script>

<template>
  <form id="new-card" data-new-card class="flex max-w-xl flex-col gap-2 rounded-lg border p-3" @submit.prevent="ask">
    <label class="flex flex-col gap-1">
      <span class="font-semibold">Who is the reader?</span>
      <textarea ref="box" v-model="reader" name="reader" rows="3" placeholder="A second-year physics student who has never programmed" aria-describedby="new-card-hint" class="border-input bg-background resize-y rounded-md border p-2" />
    </label>
    <p id="new-card-hint" class="text-muted-foreground text-xs">This fills the agent's box, where you can add to it before you send it. The card shows here once the agent has written it.</p>
    <div class="flex flex-wrap gap-2">
      <Button type="submit" size="sm" :disabled="!reader.trim()">Ask agent to write it</Button>
      <Button type="button" size="sm" variant="outline" @click="emit('close')">Cancel</Button>
    </div>
  </form>
</template>
