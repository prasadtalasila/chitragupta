<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, defineAsyncComponent, onMounted, onUpdated, ref } from "vue";

import type { StepsEntry, StepTask } from "@/api/generated/draft/dossier/status";
import { loadProblem } from "@/api/problems";
import { gate } from "@/api/reads";
import { confirmThen } from "@/authored/confirm";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { namesPeople, tintOf, toggleTint } from "@/document/tint";
import DraftName from "@/drafts/DraftName.vue";
import { step } from "@/lib/roving";
import { TASK_MARKS } from "@/steps/marks";
import { useAgentStore } from "@/stores/agent";
import { logged, OFFLINE } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { type Mode, NEEDS_WIDTH } from "./modes";
import HandMoveDialog from "./HandMoveDialog.vue";
import type { MenuAction } from "./moreActions";
import MoreMenu from "./MoreMenu.vue";
import { useHand } from "./useHand";

// Loaded on first open, to keep it out of the initial JS (the 170 KB budget).
const AuthorToggles = defineAsyncComponent(() => import("./AuthorToggles.vue"));
const ReviseForm = defineAsyncComponent(() => import("./ReviseForm.vue"));
const RollbackDialog = defineAsyncComponent(() => import("@/shell/RollbackDialog.vue"));

const ARROWS: Readonly<Record<string, string>> = { ArrowLeft: "ArrowUp", ArrowRight: "ArrowDown", Home: "Home", End: "End" };

const props = defineProps<{ draft: string; mode: Mode; fits: boolean; entry: StepsEntry | null; carry?: (() => void) | null; carryBlocked?: string | null; dirty?: boolean }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: [] }>();
const agent = useAgentStore();
const { hand, handOrAsk, moving, bound, problem } = useHand(() => props.draft, () => props.entry?.stage === "skeleton-planned");
const shell = useShellStore();
const layout = useLayoutStore();
const bar = ref<HTMLElement | null>(null);
const menuButton = ref<InstanceType<typeof Button> | null>(null);
const more = ref<InstanceType<typeof MoreMenu> | null>(null);
const busy = ref<"gate" | "stamp" | null>(null);
const refused = ref("");
const menuOpen = ref(false);
const rollbackLoaded = ref(false);
let rollbackAsked = false;
let current = 0;

const writes = computed(() => bound.value === props.draft);
const tint = computed(() => tintOf(props.draft));
const named = computed(() => namesPeople(tint.value));
const tex = computed(() => props.draft.endsWith(".tex"));
const gateTask = computed(() => taskOf("check", "gate"));
const writtenTask = computed(() => taskOf("draft", "write"));
// Prose: a stage that says so, or, for a draft from before stages were recorded, its headings.
const prose = computed(() => props.entry?.stage === "draft" || props.entry?.stage === "revised" || (props.entry?.stage === null && writtenTask.value?.state === "done"));
const revising = ref(false);
const stampTask = computed(() => taskOf("output", "stamp"));
const narrow = computed(() => layout.tier === "narrow");
const tintName = computed(() => (named.value ? "Authors" : "Agent text"));
// Below 900px, every tool the one row has no place for.
const rest = computed<MenuAction[]>(() => [
  ...(props.mode === "edit" ? [] : [{ id: "tint", label: tintName.value, pressed: tint.value.on, disabled: tex.value, note: tex.value ? "Markdown drafts only" : null, run: () => void toggleTint(props.draft) }]),
  { id: "stamp", label: "Stamp", mark: stampTask.value && TASK_MARKS[stampTask.value.state], disabled: busy.value !== null, run: () => void stamp() },
  ...(writes.value
    ? [
        { id: "take-back", heading: "Agent writes", label: "Take back", run: takeBack },
        { id: "roll-back", label: "Roll back…", run: openRollback },
      ]
    : [{ id: "hand", label: "Hand to agent", disabled: !agent.session || agent.choosing, run: handOrAsk }]),
  ...(props.carry ? [{ id: "carry", label: "Carry…", disabled: !!props.carryBlocked, note: props.carryBlocked, run: props.carry }] : []),
  ...(prose.value ? [{ id: "revise", label: "Revise…", disabled: props.dirty, note: props.dirty ? "Save first: the agent reads the saved file" : null }] : []),
]);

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
    await logged("draft gate", gate(props.draft));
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
  openRollback();
}

function openRollback(): void {
  rollbackLoaded.value = true;
  shell.rollbackOpen = true;
}

function focusMenu(): void {
  if (more.value) more.value.focus();
  else (menuButton.value?.$el as HTMLElement | undefined)?.focus();
}

onMounted(roving);
onUpdated(roving);
</script>

<template>
  <div class="flex flex-col gap-1">
    <div ref="bar" role="toolbar" aria-label="Draft" class="flex flex-wrap items-center gap-1" @keydown="onKeydown" @focusin="onFocusin">
      <span v-if="!fits && !narrow" id="needs-width" class="text-muted-foreground text-xs">{{ NEEDS_WIDTH }}</span>
      <div role="group" aria-label="View" class="me-2 flex">
        <ToggleButton
          v-if="fits || !narrow"
          data-tool
          data-mode="split"
          :pressed="mode === 'split'"
          :aria-disabled="!fits || undefined"
          :aria-describedby="fits ? undefined : 'needs-width'"
          :class="['rounded-e-none focus-visible:z-10', !fits && 'opacity-50']"
          @click="choose('split')"
        >⫼ Side by side</ToggleButton>
        <ToggleButton data-tool :class="['rounded-none border-e-0 focus-visible:z-10', fits || !narrow ? 'border-s-0' : 'rounded-s-md']" data-mode="read" :pressed="mode === 'read'" @click="choose('read')">Read</ToggleButton>
        <ToggleButton data-tool data-mode="edit" class="rounded-s-none focus-visible:z-10" :pressed="mode === 'edit'" @click="choose('edit')">Edit</ToggleButton>
      </div>
      <ToggleButton
        v-if="mode !== 'edit' && !narrow"
        data-tool
        data-tint
        :pressed="tint.on"
        :aria-disabled="tex || undefined"
        :title="tex ? 'Markdown drafts only' : 'Tint the agent\'s words no one has changed since, and the equations, code and figures it made'"
        :class="tex && 'opacity-50'"
        @click="tex || toggleTint(draft)"
      >{{ tintName }}</ToggleButton>
      <Button data-tool data-gate size="sm" variant="outline" :aria-busy="busy === 'gate' || undefined" :disabled="busy !== null" @click="runGate">
        Gate<template v-if="gateTask"><span aria-hidden="true">{{ TASK_MARKS[gateTask.state].icon }}</span><span class="sr-only">, {{ TASK_MARKS[gateTask.state].words }}</span></template>
      </Button>
      <MoreMenu v-if="narrow" ref="more" :actions="rest">
        <p v-if="bound && !writes" data-agent-note class="text-muted-foreground px-3 pb-1 text-xs">The agent writes <DraftName :draft="bound" /></p>
        <template #form="{ done }"><ReviseForm :draft="draft" @done="done" /></template>
      </MoreMenu>
      <template v-else>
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
        <template v-if="carry">
          <Button data-tool data-carry size="sm" variant="outline" :aria-disabled="carryBlocked ? true : undefined" :aria-describedby="carryBlocked ? 'carry-blocked' : undefined" :class="carryBlocked && 'opacity-50'" @click="carryBlocked || carry()">Carry…</Button>
          <span v-if="carryBlocked" id="carry-blocked" class="text-muted-foreground text-xs">{{ carryBlocked }}</span>
        </template>
        <Popover v-if="prose" v-model:open="revising">
          <PopoverTrigger as-child>
            <Button data-tool data-revise size="sm" variant="outline" :disabled="dirty" :title="dirty ? 'Save first: the agent reads the saved file' : undefined">Revise…</Button>
          </PopoverTrigger>
          <PopoverContent align="start" :collision-padding="16" aria-label="Revise this draft" class="w-[min(26rem,calc(100vw-2rem))] p-4 text-sm">
            <ReviseForm :draft="draft" @done="revising = false" />
          </PopoverContent>
        </Popover>
      </template>
    </div>
    <AuthorToggles v-if="named && tint.on && mode !== 'edit'" :draft="draft" />
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p v-if="tint.problem" data-tint-problem role="alert" class="text-destructive text-sm">{{ tint.problem }}</p>
    <p data-toolbar-refused aria-live="polite" class="text-destructive text-sm empty:hidden">{{ refused }}</p>
    <HandMoveDialog v-model:open="moving" :draft="draft" :bound="bound" @confirm="hand" />
    <RollbackDialog v-if="rollbackLoaded" v-model:open="shell.rollbackOpen" @closed="focusMenu" />
  </div>
</template>
