<script setup lang="ts">
import { ref } from "vue";

import { saveDossierFile } from "@/api/dossierFile";
import { writeProblem } from "@/api/problems";
import { saveCrediting } from "@/cards/save";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { bufferKey, buffers } from "@/editor/buffers";
import { openEditors } from "@/editor/unsaved";
import { useRenderedStore } from "@/stores/rendered";
import { useStepsStore } from "@/stores/steps";

// `files`: what is not saved, as `unsavedFiles` names it.
const props = defineProps<{ draft: string; files: readonly (string | null)[] }>();
const emit = defineEmits<{ close: []; saved: [] }>();
const steps = useStepsStore();
const rendered = useRenderedStore();
const busy = ref(false);
const problem = ref<string | null>(null);
const nameOf = (file: string | null) => file ?? "The draft";

async function saveOne(name: string | null): Promise<string | null> {
  const key = bufferKey(props.draft, name);
  const open = openEditors.get(key);
  if (open) return open.save();
  const { text, expect } = buffers.get(key)!;
  try {
    await (name === null ? saveCrediting(props.draft, text, expect) : saveDossierFile(props.draft, name, text, expect));
  } catch (error) {
    return writeProblem(error, "Save");
  }
  buffers.delete(key);
  return null;
}

async function save(): Promise<void> {
  busy.value = true;
  problem.value = null;
  for (const file of props.files) {
    const refused = await saveOne(file);
    if (refused) {
      problem.value = `${nameOf(file)}: ${refused}`;
      break;
    }
  }
  busy.value = false;
  void steps.refresh(props.draft);
  void rendered.refresh(props.draft);
  if (!problem.value) emit("saved");
}
</script>

<template>
  <Dialog :open="true" @update:open="emit('close')">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Save your changes first?</DialogTitle>
        <DialogDescription>The agent reads the saved files, and nothing here can be edited while it holds the draft. Not saved yet:</DialogDescription>
      </DialogHeader>
      <ul class="list-disc ps-5 text-sm">
        <li v-for="file in files" :key="nameOf(file)" data-unsaved-file>{{ nameOf(file) }}</li>
      </ul>
      <p v-if="problem" role="alert" class="text-destructive text-sm break-words">{{ problem }}</p>
      <DialogFooter>
        <Button variant="outline" @click="emit('close')">Cancel</Button>
        <Button data-save-hand :disabled="busy" :aria-busy="busy || undefined" @click="save">Save and hand to agent</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
