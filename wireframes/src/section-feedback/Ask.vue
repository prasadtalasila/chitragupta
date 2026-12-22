<script setup lang="ts">
import { ref } from "vue";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useAgentStore } from "@/stores/agent";
const props = defineProps<{ draft: string; dirty: boolean; editor: any }>();
const open = ref(false); const section = ref(""); const sections = ref<string[]>([]); const words = ref("");
const fill = useFillPrompt(); const agent = useAgentStore();
(window as any).__agent = agent;
function opened(now: boolean): void {
  if (!now) return;
  const lines: string[] = props.editor.text().split("\n");
  sections.value = ["Before the first section", ...lines.filter((line) => /^##+ /.test(line)).map((line) => line.replace(/^#+ /, ""))];
  const at = props.editor.cursorLine() ?? 1;
  section.value = lines.slice(0, at).filter((line) => /^##+ /.test(line)).at(-1)?.replace(/^#+ /, "") ?? sections.value[0]!;
}
function add(): void {
  open.value = false;
  const asked = words.value.trim();
  void fill(`Give me feedback on one section with the section-feedback skill.\nDraft: ${props.draft}\nSection: ${section.value}${asked ? `\nLook for: ${asked}` : ""}`, "Request added to the prompt");
}
</script>
<template>
  <span v-if="dirty" class="inline-flex items-center gap-2"><Button size="sm" variant="outline" disabled data-feedback>Feedback…</Button><span class="text-muted-foreground text-xs">Save first: the agent reads the saved file</span></span>
  <Popover v-else v-model:open="open" @update:open="opened">
    <PopoverTrigger as-child><Button size="sm" variant="outline" data-feedback>Feedback…</Button></PopoverTrigger>
    <PopoverContent align="start" class="flex w-96 flex-col gap-3 p-3 text-sm" data-feedback-form>
      <p class="font-semibold">Feedback on one section</p>
      <label class="flex flex-col gap-1"><span class="text-xs font-medium">Section</span>
        <select v-model="section" class="border-input bg-background rounded-md border p-1.5"><option v-for="one in sections" :key="one">{{ one }}</option></select>
      </label>
      <label class="flex flex-col gap-1"><span class="text-xs font-medium">What should it look for? <span class="text-muted-foreground font-normal">Optional</span></span>
        <textarea v-model="words" rows="3" data-feedback-words placeholder="e.g. Is the argument clear to a second-year student?" class="border-input bg-background resize-y rounded-md border p-2" />
      </label>
      <p v-if="agent.session?.binding?.draft !== draft" class="text-muted-foreground text-xs">This draft is not handed to the agent, so it will ask you twice before the comments appear.</p>
      <div class="flex items-center gap-2"><Button size="sm" data-feedback-add @click="add">Add to prompt</Button><Button size="sm" variant="outline" @click="open = false">Cancel</Button></div>
    </PopoverContent>
  </Popover>
</template>
