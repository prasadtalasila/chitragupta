<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { noticeOf } from "@/agent/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useAgentStore } from "@/stores/agent";

import type { Genre } from "./genres";
import { suggestedFile } from "./slug";

import { BOUND_WAIT } from "./wait";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ genre: Genre }>();

const agent = useAgentStore();
const fill = useFillPrompt();
const topic = ref("");
const file = ref("");
const edited = ref(false);
const problem = ref("");
const existing = ref(false);
const starting = ref(false);

const ready = computed(() => topic.value.trim() !== "" && file.value.trim() !== "" && !starting.value);

watch(topic, (text) => {
  if (!edited.value) file.value = suggestedFile(text, props.genre.suffix);
});
watch(open, (now) => {
  if (!now) return;
  topic.value = "";
  file.value = "";
  edited.value = false;
  problem.value = "";
  existing.value = false;
});

function boundTo(path: string): Promise<boolean | null> {
  return new Promise((done) => {
    const seen = () => (agent.session?.binding?.draft === path ? agent.session.binding.new : null);
    if (seen() !== null) return done(seen());
    const timer = setTimeout(() => { stop(); done(null); }, BOUND_WAIT);
    // Its first change is the binding's: the value starts as null.
    const stop = watch(seen, (found) => {
      clearTimeout(timer);
      stop();
      done(found);
    });
  });
}

async function start(): Promise<void> {
  const path = file.value.trim();
  starting.value = true;
  problem.value = "";
  const refused = await agent.claim(path);
  if (refused) {
    problem.value = noticeOf(refused);
    starting.value = false;
    return;
  }
  existing.value = (await boundTo(path)) === false;
  starting.value = false;
  if (!existing.value) await ask();
}

// Fills the prompt box and sends nothing: the person reads it and sends it.
async function ask(): Promise<void> {
  open.value = false;
  const { label, skill } = props.genre;
  await fill(`Start a ${label} in ${file.value.trim()} with the ${skill} skill. Topic: ${topic.value.trim()}.`, "Draft request added to the prompt");
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>New {{ genre.label.toLowerCase() }}</DialogTitle>
        <DialogDescription>The conversation will write this draft once you start it. Nothing is sent until you send it.</DialogDescription>
      </DialogHeader>
      <form v-if="!existing" class="flex flex-col gap-3" @submit.prevent="ready && start()">
        <label class="flex flex-col gap-1 text-sm">
          What is it about?
          <textarea v-model="topic" rows="2" class="border-input bg-background rounded-md border px-2 py-1" />
        </label>
        <label class="flex flex-col gap-1 text-sm">
          File
          <input
            v-model="file"
            type="text"
            aria-describedby="new-draft-hint new-draft-problem"
            class="border-input bg-background h-9 rounded-md border px-2 font-mono text-xs"
            @input="edited = true"
          >
        </label>
        <p id="new-draft-hint" class="text-muted-foreground text-xs">
          A draft that may gain figures is best in its own directory, such as content/drafts/topic/{{ genre.id }}{{ genre.suffix }}.
        </p>
        <p id="new-draft-problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
        <DialogFooter>
          <Button type="submit" :disabled="!ready">Start</Button>
        </DialogFooter>
      </form>
      <div v-else class="flex flex-col gap-3">
        <p role="status">{{ file.trim() }} exists already, so the conversation now writes it.</p>
        <DialogFooter>
          <Button @click="ask">Add the request to the prompt</Button>
        </DialogFooter>
      </div>
    </DialogContent>
  </Dialog>
</template>
