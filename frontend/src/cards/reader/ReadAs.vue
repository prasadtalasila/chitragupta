<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { writeProblem } from "@/api/problems";
import { getTaught } from "@/api/reader";
import AskForm from "@/cards/AskForm.vue";
import { type Part, partsOf } from "@/cards/parts";
import { patiently } from "@/cards/sources/runs";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useShowPane } from "@/composables/useShowPane";
import { useAgentStore } from "@/stores/agent";
import { useProfileStore } from "@/stores/profile";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";
import HandMoveDialog from "@/workspace/HandMoveDialog.vue";
import { useHand } from "@/workspace/useHand";

import { readAsk, readHere } from "./ask";
import { WAITED } from "./reads";

const WHOLE = -1;
const HANDS = "The agent reads as this reader and leaves the text as it is. To file what it finds it must hold the draft, so this hands it over: you cannot edit the draft until you take it back, with the Take back button under the toolbar of Draft › Content.";

// `last`: the cards the draft was read with, the newest reading first. `label`: the button's own words.
const props = withDefaults(defineProps<{ draft: string; dirty: boolean; said: string; last: readonly string[]; label?: string }>(), { label: "Read as…" });
const [agent, profile, shell, steps] = [useAgentStore(), useProfileStore(), useShellStore(), useStepsStore()];
const [fill, showPane] = [useFillPrompt(), useShowPane()];
const open = ref(false);
const picked = ref<string | null>(null);
const parts = ref<Part[] | null>(null);
const part = ref(WHOLE);
const inBook = ref(false);
const alone = ref(false);
const problem = ref<string | null>(null);

const usable = computed(() => (profile.cards ?? []).filter((one) => !one.problems).map((one) => one.name));
const card = computed(() => [picked.value, ...props.last].find((name) => name !== null && usable.value.includes(name)) ?? usable.value[0] ?? null);
// There no other agent can be started (docs/HARNESS.md), and one that wrote the draft must not read it.
const lone = computed(() => agent.session?.harness === "opencode");
// With the draft not handed over, `review reader` prints and files nothing, and the reading would be lost.
const holds = computed(() => agent.holding === props.draft);
const { hand, handOrAsk, moving, unsaved, bound, busy, problem: unhanded } = useHand(() => props.draft, undefined, put);
// Said in the form, which a question asked before it has closed.
watch(unhanded, (now) => now && (open.value = true));
const begun = computed(() => Boolean(agent.session?.resumed) || agent.items.some((item) => item.kind === "prompt"));

watch(open, async (now) => {
  if (!now) return void (unhanded.value = "");
  problem.value = null;
  [picked.value, parts.value, part.value, inBook.value, alone.value] = [null, null, WHOLE, false, false];
  try {
    const [found] = await Promise.all([partsOf(props.draft), profile.load()]);
    parts.value = found;
    if (card.value === null) return void (problem.value = profile.problem);
    inBook.value = (await patiently(() => getTaught(props.draft, card.value!), () => open.value, WAITED))?.book != null;
  } catch (error) {
    problem.value = writeProblem(error);
  }
});

const named = ({ title, start, repeated }: Part, wrap: (line: string) => string) => (repeated ? `${title}${wrap(`line ${start}`)}` : title);

// Built when it is pressed, and put in the box once the draft is handed over: the form may have gone by then.
let request = "";
function add(): void {
  const chosen = parts.value![part.value];
  const reading = { draft: props.draft, card: card.value!, part: chosen ? named(chosen, (line) => `, ${line}`) : "the whole draft", alone: alone.value };
  request = lone.value ? readHere(reading, steps.drafts[props.draft]?.entry?.dossier ?? null) : readAsk(reading);
  if (holds.value) put();
  else handOrAsk();
}

function put(): void {
  open.value = false;
  void fill(request, "Request added to the prompt");
}

// The question is the Agent pane's own, drawn only while that pane is.
async function startNew(): Promise<void> {
  open.value = false;
  await showPane("agent");
  shell.newConversationOpen = true;
}
</script>

<template>
  <AskForm v-model:open="open" name="read-as" :label="label" title="Read this draft as" :dirty="dirty" :said="said" :ready="parts !== null && card !== null && !(lone && begun) && (holds || agent.canHand) && !busy" :adds="busy ? 'Handing over…' : holds ? undefined : 'Hand over and add to prompt'" :busy="busy" @add="add">
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <label class="flex flex-col gap-1">
      <span class="text-xs font-medium">Reader card</span>
      <select data-read-as-card :value="card" :disabled="card === null" class="border-input bg-background w-full rounded-md border p-1.5" @change="picked = ($event.target as HTMLSelectElement).value">
        <option v-for="one in profile.cards" :key="one.name" :value="one.name" :disabled="one.problems > 0">{{ profile.labelOf(one.name) }} ({{ one.problems ? "has problems" : one.sample ? "sample" : "yours" }})</option>
      </select>
    </label>
    <label class="flex flex-col gap-1">
      <span class="text-xs font-medium">Part</span>
      <select v-model="part" data-read-as-part :disabled="parts === null" class="border-input bg-background w-full rounded-md border p-1.5">
        <option :value="WHOLE">The whole draft</option>
        <option v-for="(one, index) in parts" :key="one.start" :value="index">{{ named(one, (line) => ` (${line})`) }}</option>
      </select>
    </label>
    <label v-if="inBook" class="flex items-center gap-2">
      <input v-model="alone" type="checkbox" data-read-as-alone />
      Read it by itself, without the earlier chapters
    </label>
    <p v-if="lone" data-read-as-harness class="bg-accent rounded px-2 py-1 text-xs">
      {{
        begun
          ? `OpenCode starts no separate agent here, and this conversation may have written the draft, so the reading needs a new conversation. Start one below, then press ${label} again.`
          : "OpenCode starts no separate agent here, so this new conversation does the reading: send the request as its first message."
      }}
    </p>
    <p v-else-if="holds" class="text-muted-foreground text-xs">A separate agent reads. It changes no text.</p>
    <p v-if="!holds && !(lone && begun)" data-read-as-hand class="bg-accent rounded px-2 py-1 text-xs">
      {{ agent.session ? (agent.cannotHand ?? HANDS) : "The agent is not connected." }}
    </p>
    <p v-if="unhanded" role="alert" class="text-destructive">{{ unhanded }}</p>
    <template v-if="lone && begun" #action><Button type="button" size="sm" @click="startNew">New conversation…</Button></template>
  </AskForm>
  <HandMoveDialog v-model:open="moving" v-model:unsaved="unsaved" :draft="draft" :bound="bound" @confirm="hand" @saved="handOrAsk" />
</template>
