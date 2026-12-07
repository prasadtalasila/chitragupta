<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, defineAsyncComponent, onMounted, onUpdated, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import type { StepsEntry, StepTask } from "@/api/generated/draft/dossier/status";
import { loadProblem } from "@/api/problems";
import { gate } from "@/api/reads";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import DraftName from "@/drafts/DraftName.vue";
import { step } from "@/lib/roving";
import { TASK_MARKS } from "@/steps/marks";
import { useAgentStore } from "@/stores/agent";
import { logged, OFFLINE } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { useGateMarksStore } from "@/stores/gateMarks";
import { useShellStore } from "@/stores/shell";

import { type Mode, NEEDS_WIDTH } from "./modes";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const RollbackDialog = defineAsyncComponent(() => import("@/shell/RollbackDialog.vue"));

const ARROWS: Readonly<Record<string, string>> = { ArrowLeft: "ArrowUp", ArrowRight: "ArrowDown", Home: "Home", End: "End" };

const props = defineProps<{ draft: string; mode: Mode; fits: boolean; entry: StepsEntry | null }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: [] }>();
const agent = useAgentStore();
const gates = useGateMarksStore();
const shell = useShellStore();
const layout = useLayoutStore();
const bar = ref<HTMLElement | null>(null);
const menuButton = ref<InstanceType<typeof Button> | null>(null);
const busy = ref<"gate" | "stamp" | null>(null);
const problem = ref("");
const refused = ref("");
const menuOpen = ref(false);
const moving = ref(false);
const rollbackLoaded = ref(false);
let rollbackAsked = false;
let current = 0;

const bound = computed(() => agent.session?.binding?.draft ?? null);
const writes = computed(() => bound.value === props.draft);
const gateTask = computed(() => taskOf("check", "gate"));
const stampTask = computed(() => taskOf("output", "stamp"));

function taskOf(stage: string, id: string): StepTask | null {
  return props.entry?.stages.find((found) => found.id === stage)?.tasks.find((task) => task.id === id) ?? null;
}

function tools(): HTMLElement[] {
  return [...bar.value!.querySelectorAll<HTMLElement>("[data-tool]")];
}

// One tool in the tab order; the arrows move along the bar.
function roving(): void {
  tools().forEach((tool, index) => (tool.tabIndex = index === current ? 0 : -1));
}

function onKeydown(event: KeyboardEvent): void {
  const all = tools();
  const index = all.indexOf(event.target as HTMLElement);
  const next = index === -1 || !ARROWS[event.key] ? null : step(ARROWS[event.key]!, index, all.length);
  if (next === null) return;
  event.preventDefault();
  current = next;
  roving();
  all[next]!.focus();
}

function onFocusin(event: FocusEvent): void {
  const index = tools().indexOf(event.target as HTMLElement);
  if (index === -1) return;
  current = index;
  roving();
}

function choose(mode: Mode): void {
  if (mode !== "split" || props.fits) emit("mode", mode);
}

function sayRefused(tool: string, error: unknown): void {
  if (!layout.consoleShown) refused.value = `${tool} refused: ${loadProblem(error, "list") ?? OFFLINE}`;
}

async function runGate(): Promise<void> {
  busy.value = "gate";
  refused.value = "";
  try {
    gates.gated(props.draft, await logged("draft gate", gate(props.draft)));
    emit("changed");
  } catch (error) {
    sayRefused("Gate", error);
  } finally {
    busy.value = null;
  }
}

async function stamp(): Promise<void> {
  busy.value = "stamp";
  refused.value = "";
  try {
    if (await confirmThen("/api/draft/dossier/stamp", { draft: props.draft }, { action: "Stamp" })) emit("changed");
  } catch (error) {
    sayRefused("Stamp", error);
  } finally {
    busy.value = null;
  }
}

async function hand(): Promise<void> {
  moving.value = false;
  const refused = await agent.claim(props.draft);
  problem.value = refused ? noticeOf(refused) : "";
}

function handOrAsk(): void {
  if (bound.value) moving.value = true;
  else void hand();
}

function takeBack(): void {
  menuOpen.value = false;
  void agent.bind(null);
}

// Opened once the menu has closed, so the menu's own focus return does not pull focus out of the dialog.
function askRollback(): void {
  rollbackAsked = true;
  menuOpen.value = false;
}

function menuClosed(event: Event): void {
  if (!rollbackAsked) return;
  rollbackAsked = false;
  event.preventDefault();
  rollbackLoaded.value = true;
  shell.rollbackOpen = true;
}

function focusMenu(): void {
  (menuButton.value?.$el as HTMLElement | undefined)?.focus();
}

onMounted(roving);
onUpdated(roving);
</script>

<template>
  <div class="flex flex-col gap-1">
    <div ref="bar" role="toolbar" aria-label="Draft" class="flex flex-wrap items-center gap-1" @keydown="onKeydown" @focusin="onFocusin">
      <div role="group" aria-label="View" class="flex gap-1">
        <Button
          data-tool
          data-mode="split"
          size="sm"
          variant="outline"
          :aria-pressed="mode === 'split'"
          :aria-disabled="!fits || undefined"
          :aria-describedby="fits ? undefined : 'needs-width'"
          :class="!fits && 'opacity-50'"
          @click="choose('split')"
        >⫼ Side by side</Button>
        <span v-if="!fits" id="needs-width" class="sr-only">{{ NEEDS_WIDTH }}</span>
        <span v-if="!fits" aria-hidden="true" class="text-muted-foreground self-center text-xs">{{ NEEDS_WIDTH }}</span>
        <Button data-tool data-mode="read" size="sm" variant="outline" :aria-pressed="mode === 'read'" @click="choose('read')">Read</Button>
        <Button data-tool data-mode="edit" size="sm" variant="outline" :aria-pressed="mode === 'edit'" @click="choose('edit')">Edit</Button>
      </div>
      <Button data-tool data-gate size="sm" variant="outline" :aria-busy="busy === 'gate' || undefined" :disabled="busy !== null" @click="runGate">
        Gate<template v-if="gateTask"><span aria-hidden="true">{{ TASK_MARKS[gateTask.state].icon }}</span><span class="sr-only">, {{ TASK_MARKS[gateTask.state].words }}</span></template>
      </Button>
      <Button data-tool data-stamp size="sm" variant="outline" :aria-busy="busy === 'stamp' || undefined" :disabled="busy !== null" @click="stamp">
        Stamp<template v-if="stampTask"><span aria-hidden="true">{{ TASK_MARKS[stampTask.state].icon }}</span><span class="sr-only">, {{ TASK_MARKS[stampTask.state].words }}</span></template>
      </Button>
      <Popover v-if="writes" v-model:open="menuOpen">
        <PopoverTrigger as-child>
          <Button ref="menuButton" data-tool data-agent-menu size="sm" variant="outline">Agent writes<ChevronDown aria-hidden="true" /></Button>
        </PopoverTrigger>
        <PopoverContent align="end" class="flex w-48 flex-col gap-1 p-1" @close-auto-focus="menuClosed">
          <Button variant="ghost" size="sm" class="justify-start" data-take-back @click="takeBack">Take back</Button>
          <Button variant="ghost" size="sm" class="justify-start" data-roll-back @click="askRollback">Roll back…</Button>
        </PopoverContent>
      </Popover>
      <template v-else>
        <Button data-tool data-hand size="sm" variant="outline" :disabled="!agent.session || agent.choosing" @click="handOrAsk">Hand to agent</Button>
        <span v-if="bound" data-agent-note class="text-muted-foreground text-xs">The agent writes <DraftName :draft="bound" /></span>
      </template>
    </div>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p data-toolbar-refused aria-live="polite" class="text-destructive text-sm empty:hidden">{{ refused }}</p>
    <Dialog v-model:open="moving">
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Hand this draft to the agent?</DialogTitle>
          <DialogDescription>
            The agent writes <DraftName v-if="bound" :draft="bound" /> now. It will write <DraftName :draft="draft" /> instead, and may no longer write
            <DraftName v-if="bound" :draft="bound" />.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
          <Button data-move-grant @click="hand">Hand to agent</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    <RollbackDialog v-if="rollbackLoaded" v-model:open="shell.rollbackOpen" @closed="focusMenu" />
  </div>
</template>
