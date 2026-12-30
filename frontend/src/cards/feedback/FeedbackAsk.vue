<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { skillFor } from "@/agent/skill";
import { writeProblem } from "@/api/problems";
import AskForm from "@/cards/AskForm.vue";
import { type Part, partsOf } from "@/cards/parts";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useAgentStore } from "@/stores/agent";

const ABOVE: Part = { title: "The text above the first section", start: 0, repeated: false };

const props = defineProps<{ draft: string; dirty: boolean; said: string; cursor: () => number }>();
const agent = useAgentStore();
const fill = useFillPrompt();
const open = ref(false);
const sections = ref<Part[]>([]);
const chosen = ref(0);
const words = ref("");
const problem = ref<string | null>(null);
const handed = computed(() => agent.holding === props.draft);

watch(open, async (now) => {
  if (!now) return;
  problem.value = null;
  sections.value = [];
  const line = props.cursor();
  try {
    sections.value = [ABOVE, ...(await partsOf(props.draft))];
    chosen.value = sections.value.findLastIndex((one) => one.start <= line);
  } catch (error) {
    problem.value = writeProblem(error);
  }
});

function request(): string {
  const { title, start } = sections.value[chosen.value]!;
  const asked = words.value.trim();
  return [
    `Give me feedback on one section with the ${skillFor("section-feedback")} skill.`,
    `Draft: ${props.draft}`,
    `Section: ${start ? `${title} (line ${start})` : "the text above the first section"}`,
    ...(asked ? [`Look for: ${asked}`] : []),
    "Run review feedback with --json, so the comments show beside the text.",
  ].join("\n");
}

function add(): void {
  open.value = false;
  void fill(request(), "Request added to the prompt");
}
</script>

<template>
  <AskForm v-model:open="open" name="feedback" label="Feedback…" title="Feedback on one section" :dirty="dirty" :said="said" :ready="sections.length > 0" @add="add">
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <label class="flex flex-col gap-1">
      <span class="text-xs font-medium">Section</span>
      <select v-model="chosen" data-feedback-section :disabled="!sections.length" class="border-input bg-background w-full rounded-md border p-1.5">
        <option v-for="(one, index) in sections" :key="one.start" :value="index">{{ one.title }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1">
      <span class="text-xs font-medium">What should it look for? <span class="text-muted-foreground font-normal">Optional</span></span>
      <textarea v-model="words" rows="3" data-feedback-words placeholder="e.g. Is the argument clear to a second-year student?" class="border-input bg-background resize-y rounded-md border p-2" />
    </label>
    <p v-if="!handed" data-feedback-twice class="text-muted-foreground text-xs">This draft is not handed to the agent, so it will ask you twice before the comments appear.</p>
  </AskForm>
</template>
