<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";

import { type Answer, applyCarry, type CarryBody, getCarryTargets, planCarry } from "@/api/carry";
import { Refusal } from "@/api/client";
import { getFigure } from "@/api/dossierFile";
import type { Carried } from "@/api/generated/api/carried";
import type { CarryTargets } from "@/api/generated/api/carry-targets";
import type { CarryPayload } from "@/api/generated/draft/carry";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { twinOf } from "@/document/render";
import { logged } from "@/stores/console";

import CarryChoices from "./CarryChoices.vue";
import CarryReview from "./CarryReview.vue";
import CarryWhere from "./CarryWhere.vue";
import { nameOf, placed, summary, unsaved } from "./labels";
import type { Picked } from "./where";

const props = defineProps<{ source: string; picked: Picked; move: boolean; moveBlocked: string | null }>();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ done: [answer: Carried] }>();

type Step = "where" | "choices" | "review";
const STEPS: readonly [Step, string][] = [["where", "Choose where"], ["choices", "Choices (only if any)"], ["review", "Review"]];

const step = ref<Step>("where");
const move = ref(props.move && props.moveBlocked === null);
const targets = ref<CarryTargets | null>(null);
const target = ref<string | null>(null);
const position = ref("end");
const answers = reactive<Partial<Record<Answer, string>>>({});
const refs = reactive<Record<string, string>>({});
const addToSpec = ref(false);
const plan = ref<CarryPayload | null>(null);
// The body the shown plan was made from: Apply sends exactly this, never answers whose re-plan failed or is pending.
let shown: CarryBody | null = null;
let asking = 0;
const epoch = ref(0);
const twins = reactive<Record<string, string>>({});
const busy = ref(false);
const problem = ref("");
const conflict = ref(false);

const verb = computed(() => (move.value ? "Move" : "Copy"));
const what = computed(() => (props.picked.kind === "section" ? `the section “${props.picked.value}”` : `lines ${props.picked.value.replace("-", "–")}`));
// Read only once a plan has answered: the choices and the review steps come after it.
const asked = computed(() => plan.value!.choices.filter((choice) => choice.flag !== "--on-ref"));
const questions = computed(() => new Set(asked.value.map((choice) => choice.flag)).size);
const where = computed(() => `${verb.value} to ${nameOf(plan.value!.target)}, ${placed(plan.value!.position)}`);
const dossierFiles = computed(() => new Set(plan.value!.writes.filter((write) => write.path.startsWith("content/dossiers/")).map((write) => write.path)).size);

async function load(): Promise<void> {
  try {
    targets.value = await getCarryTargets(props.source);
    target.value = targets.value.targets.find((found) => !unsaved(found.draft))?.draft ?? null;
  } catch (error) {
    problem.value = writeProblem(error);
  }
}
void load();
watch(target, () => (position.value = "end"));

function at(): Pick<CarryBody, "before" | "end"> {
  const [kind, heading] = [position.value.slice(0, position.value.indexOf(":")), position.value.slice(position.value.indexOf(":") + 1)];
  const before = kind === "outline" ? targets.value!.targets.find((found) => found.draft === target.value)!.unwritten.find((found) => found.heading === heading)!.before : kind === "before" ? heading : null;
  return before === null ? { end: true } : { before };
}

function body(): CarryBody {
  const chosen = props.picked.kind === "section" ? { section: props.picked.value } : { blocks: props.picked.value };
  return { source: props.source, target: target.value!, ...chosen, ...at(), move: move.value, ...(addToSpec.value ? { add_to_spec: true } : {}), answers: { ...answers }, refs: { ...refs } };
}

async function figures(found: CarryPayload): Promise<void> {
  for (const file of found.files.filter((each) => each.kind === "figure" && !(each.ref in twins))) {
    twins[file.ref] = await getFigure(props.source, twinOf(file.ref)).then((blob) => blob.text(), () => "(no .txt twin)");
  }
}

// Only the latest re-plan's answer is kept, and only it ends `busy`: "stale" when a later one was asked meanwhile.
async function replan(): Promise<"planned" | "failed" | "stale"> {
  const mine = ++asking;
  const sent = body();
  busy.value = true;
  problem.value = "";
  conflict.value = false;
  try {
    const found = await planCarry(sent);
    if (mine !== asking) return "stale";
    [plan.value, shown] = [found, sent];
    void figures(found);
    return "planned";
  } catch (error) {
    if (mine !== asking) return "stale";
    problem.value = writeProblem(error);
    return "failed";
  } finally {
    if (mine === asking) busy.value = false;
  }
}

// A failed re-plan puts every answer and tick back as the shown plan has them, and redraws the inputs the click changed.
async function retried(put: () => void): Promise<void> {
  put();
  if ((await replan()) !== "failed") return;
  for (const key of Object.keys(answers) as Answer[]) delete answers[key];
  for (const key of Object.keys(refs)) delete refs[key];
  Object.assign(answers, shown!.answers);
  Object.assign(refs, shown!.refs);
  addToSpec.value = shown!.add_to_spec ?? false;
  epoch.value++;
}

async function next(): Promise<void> {
  if (step.value === "where") {
    for (const key of Object.keys(answers) as Answer[]) delete answers[key];
    for (const key of Object.keys(refs)) delete refs[key];
    addToSpec.value = false;
    if ((await replan()) !== "planned") return;
    step.value = asked.value.length ? "choices" : "review";
  } else step.value = "review";
}

function back(): void {
  problem.value = "";
  step.value = step.value === "review" && asked.value.length ? "choices" : "where";
}

async function answer(name: Answer, taken: string): Promise<void> {
  await retried(() => (answers[name] = taken));
}

async function tick(subject: string, bring: boolean): Promise<void> {
  await retried(() => (refs[subject] = bring ? "bring" : "leave"));
}

async function spec(add: boolean): Promise<void> {
  await retried(() => (addToSpec.value = add));
}

async function apply(): Promise<void> {
  busy.value = true;
  problem.value = "";
  try {
    const done = await logged("draft carry", applyCarry(shown!, plan.value!), { brief: (found) => `Carry ${found.carry}: ${summary(found)}.\nSnapshots: ${found.snapshots.join(", ")}.` });
    open.value = false;
    emit("done", done);
  } catch (error) {
    problem.value = writeProblem(error);
    conflict.value = error instanceof Refusal && error.code === "conflict";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent data-carry-dialog :data-step="step" class="flex max-h-[92dvh] flex-col gap-3 overflow-hidden sm:max-w-4xl">
      <DialogHeader>
        <DialogTitle>{{ step === "review" ? "Review what travels" : step === "choices" ? `${questions} ${questions === 1 ? "choice" : "choices"} to confirm` : `${verb} ${picked.kind === "section" ? "section" : "blocks"} to another draft` }}</DialogTitle>
        <DialogDescription>
          <span v-if="step === 'review'" data-where>{{ where }}</span>
          <span v-else>From {{ nameOf(source) }}: {{ what }}.</span>
        </DialogDescription>
        <ol aria-label="Steps" class="text-muted-foreground flex flex-wrap gap-x-2 text-xs">
          <li v-for="[id, label] in STEPS" :key="id" :aria-current="step === id ? 'step' : undefined" :class="step === id && 'text-foreground font-semibold'">{{ label }}</li>
        </ol>
      </DialogHeader>
      <div class="min-h-0 flex-1 overflow-y-auto pe-1">
        <p v-if="!targets && !problem" role="status" class="text-sm">Loading the drafts…</p>
        <template v-else-if="targets">
          <p v-if="!targets.eligible" role="alert" class="text-sm">{{ targets.reason }}</p>
          <CarryWhere v-else-if="step === 'where'" v-model:move="move" v-model:target="target" v-model:position="position" :source="source" :targets="targets" :move-blocked="moveBlocked" />
          <CarryChoices v-else-if="step === 'choices'" :key="epoch" :choices="asked" :busy="busy" @answer="answer" />
          <CarryReview v-else :key="epoch" :plan="plan!" :twins="twins" :busy="busy" @tick="tick" @spec="spec" @go="open = false" />
        </template>
      </div>
      <p v-if="problem" role="alert" data-carry-problem class="text-destructive text-sm">{{ problem }}</p>
      <DialogFooter class="flex-wrap items-center gap-2 sm:justify-between">
        <p data-carry-footer class="text-muted-foreground text-xs">{{ step === "review" && plan ? `Writes: ${nameOf(plan.target)}${plan.kind === "move" ? ` and ${nameOf(plan.source)}` : ""}, and ${dossierFiles} dossier ${dossierFiles === 1 ? "file" : "files"}` : "Nothing is written until you confirm on the review step." }}</p>
        <div class="flex gap-2">
          <Button v-if="step === 'where'" variant="outline" @click="open = false">Cancel</Button>
          <Button v-else variant="outline" :disabled="busy" @click="back">← Back</Button>
          <Button v-if="conflict" variant="outline" data-replan :disabled="busy" @click="replan">Look at it again</Button>
          <Button v-if="step !== 'review'" data-carry-next :disabled="busy || !target || !targets?.eligible" @click="next">{{ step === "choices" ? "Continue to review" : "Next →" }}</Button>
          <Button v-else data-carry-apply :disabled="busy || conflict" @click="apply">{{ verb }} now</Button>
        </div>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
