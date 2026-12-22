<script setup lang="ts">
import { computed, ref } from "vue";

import { getSections } from "@/api/feedback";
import type { DossierSectionsPayload } from "@/api/generated/draft/dossier/sections";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useAgentStore } from "@/stores/agent";

type Section = Pick<DossierSectionsPayload["sections"][number], "title" | "start">;

const ABOVE: Section = { title: "The text above the first section", start: 0 };
// A Markdown `#` is the draft's title, and LaTeX cuts no deeper than \subsection, as `draft diff` reads them.
const FIRST_LEVEL = 2;
const DEEPEST_TEX = 3;

const props = defineProps<{ draft: string; dirty: boolean; cursor: () => number | null }>();
const agent = useAgentStore();
const fill = useFillPrompt();
const open = ref(false);
const sections = ref<Section[]>([]);
const chosen = ref(0);
const words = ref("");
const problem = ref<string | null>(null);
const handed = computed(() => agent.session?.binding?.draft === props.draft);

const starts = (level: number) => (props.draft.endsWith(".tex") ? level <= DEEPEST_TEX : level >= FIRST_LEVEL);

async function opened(now: boolean): Promise<void> {
  if (!now) return;
  problem.value = null;
  sections.value = [];
  const line = props.cursor() ?? 0;
  try {
    const found = await getSections(props.draft);
    sections.value = [ABOVE, ...found.sections.filter((one) => starts(one.level))];
    chosen.value = sections.value.findLastIndex((one) => one.start <= line);
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

function request(): string {
  const { title, start } = sections.value[chosen.value]!;
  const skill = agent.session?.harness === "opencode" ? "section-feedback-opencode" : "section-feedback";
  const asked = words.value.trim();
  return [
    `Give me feedback on one section with the ${skill} skill.`,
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
  <span v-if="dirty" class="inline-flex items-center gap-2">
    <Button size="sm" variant="outline" disabled data-feedback>Feedback…</Button>
    <span class="text-muted-foreground text-xs">Save first: the agent reads the saved file</span>
  </span>
  <Popover v-else v-model:open="open" @update:open="opened">
    <PopoverTrigger as-child><Button size="sm" variant="outline" data-feedback>Feedback…</Button></PopoverTrigger>
    <PopoverContent align="start" :collision-padding="16" aria-label="Feedback on one section" data-feedback-form class="w-[min(24rem,calc(100vw-2rem))] p-3 text-sm">
      <form class="flex flex-col gap-3" @submit.prevent="add">
        <p class="font-semibold">Feedback on one section</p>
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
        <div class="flex items-center gap-2">
          <Button type="submit" size="sm" data-feedback-add :disabled="!sections.length">Add to prompt</Button>
          <Button type="button" size="sm" variant="outline" @click="open = false">Cancel</Button>
        </div>
      </form>
    </PopoverContent>
  </Popover>
</template>
