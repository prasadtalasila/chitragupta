<script setup lang="ts">
import { computed, ref } from "vue";

import { writeSections } from "@/api/notes";
import { writeProblem } from "@/api/problems";
import { SAVE_FIRST } from "@/carry/labels";
import { Button } from "@/components/ui/button";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

// `there`: the file is shown, so writing it replaces what may be the author's own edits. `onWrote` is a prop, not an
// emit: Vue drops an emit once the person has left the tab, and the write may end after that.
const props = defineProps<{ draft: string; there: boolean; dirty: boolean; onWrote?: () => void }>();
const asking = ref(false);
const busy = ref(false);
const problem = ref("");
const label = computed(() => (props.there ? "Write it from the draft…" : "Write it from the draft"));

async function write(): Promise<void> {
  asking.value = false;
  busy.value = true;
  problem.value = "";
  try {
    await logged("draft dossier sections", writeSections(props.draft), { open: false });
    useShellStore().said = "Done: Write it from the draft";
    props.onWrote?.();
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}

function press(): void {
  if (props.there) asking.value = true;
  else void write();
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-2 text-sm">
    <template v-if="asking && !dirty">
      <p data-replace-sections>This replaces sections.md with the draft's headings and the papers cited under each. Anything you added to it goes.</p>
      <Button size="sm" @click="write">Replace it</Button>
      <Button size="sm" variant="outline" @click="asking = false">Cancel</Button>
    </template>
    <template v-else>
      <Button size="sm" variant="outline" :disabled="dirty || busy" :aria-busy="busy || undefined" :aria-describedby="dirty ? 'sections-wait' : undefined" @click="press">{{ label }}</Button>
      <span v-if="dirty" id="sections-wait" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</span>
    </template>
    <p v-if="problem" data-sections-problem role="alert" class="text-destructive basis-full">{{ problem }}</p>
  </div>
</template>
