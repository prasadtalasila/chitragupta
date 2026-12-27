<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { computed, defineAsyncComponent, onMounted, onUpdated, ref, watch } from "vue";

import type { StepsEntry, StepTask } from "@/api/generated/draft/dossier/status";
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
import { useConsoleStore } from "@/stores/console";
import { useOutcomeStore } from "@/stores/outcome";
import { useShellStore } from "@/stores/shell";

import { type Mode, NEEDS_WIDTH } from "./modes";
import { HELD_ID, useHold } from "./hold";
import HandMoveDialog from "./HandMoveDialog.vue";
import HeldNote from "./HeldNote.vue";
import type { MenuAction } from "./moreActions";
import MoreMenu from "./MoreMenu.vue";
import { TOOL_NAMES } from "./toolNames";
import { useHand } from "./useHand";
import { useOneRow } from "./useOneRow";
import { useReferences } from "./useReferences";

// Loaded on first open, to keep it out of the initial JS (the 170 KB budget).
const AuthorToggles = defineAsyncComponent(() => import("./AuthorToggles.vue"));
const ReviseForm = defineAsyncComponent(() => import("./ReviseForm.vue"));
const RollbackDialog = defineAsyncComponent(() => import("@/shell/RollbackDialog.vue"));

const TINT_TITLE = `Tint the agent's words no one has changed since, and the equations, code and figures it made · ${TOOL_NAMES.tint.command}`;
const TINT_BLOCKED = "Markdown drafts only";
const SAVE_FIRST = "Save first: the agent reads the saved file";

const ARROWS: Readonly<Record<string, string>> = { ArrowLeft: "ArrowUp", ArrowRight: "ArrowDown", Home: "Home", End: "End" };

// `name`: the dossier's file shown, and none is the draft. `references`: the draft itself is shown, and none of its dossier's files.
const props = defineProps<{ draft: string; name?: string | null; mode: Mode; fits: boolean; entry: StepsEntry | null; expect: string; carry?: (() => void) | null; carryBlocked?: string | null; dirty?: boolean; references?: boolean; editInView?: (event: MouseEvent) => void }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: []; moved: [] }>();
const agent = useAgentStore();
const { hand, handOrAsk, moving, unsaved, bound, problem } = useHand(() => props.draft, () => props.entry?.stage === "skeleton-planned");
const { held } = useHold(() => props.draft);
const shut = computed(() => (held.value ? { "aria-disabled": true, "aria-describedby": HELD_ID } : {}));
const shell = useShellStore();
const log = useConsoleStore();
const outcomes = useOutcomeStore();
const bar = ref<HTMLElement | null>(null);
const menuButton = ref<InstanceType<typeof Button> | null>(null);
const more = ref<InstanceType<typeof MoreMenu> | null>(null);
const busy = ref<"gate" | "stamp" | "references" | null>(null);
const [menuOpen, rollbackLoaded] = [ref(false), ref(false)];
let [rollbackAsked, current] = [false, 0];

const writes = computed(() => bound.value === props.draft);
const tint = computed(() => tintOf(props.draft));
const tex = computed(() => props.draft.endsWith(".tex"));
const gateTask = computed(() => taskOf("check", "gate"));
const writtenTask = computed(() => taskOf("draft", "write"));
// Prose: a stage that says so, or, for a draft from before stages were recorded, its headings.
const prose = computed(() => props.entry?.stage === "draft" || props.entry?.stage === "revised" || (props.entry?.stage === null && writtenTask.value?.state === "done"));
const revising = ref(false);
const stampTask = computed(() => taskOf("output", "stamp"));
const references = useReferences(props, busy, () => taskOf("output", "references"), () => emit("moved"));

interface Tool {
  id: "revise" | "hand" | "gate" | "stamp" | "tint" | "carry";
  actions: MenuAction[];
}
// In the order of use; what the one row has no place for goes to the menu, from the right.
const all = computed<Tool[]>(() => [
  ...(prose.value ? [{ id: "revise" as const, actions: [{ id: "revise", label: "Revise…", disabled: props.dirty, note: props.dirty ? SAVE_FIRST : null }] }] : []),
  {
    id: "hand",
    actions: writes.value
      ? [
          { id: "take-back", heading: "Agent writes", label: "Take back", run: takeBack },
          { id: "roll-back", label: "Roll back…", last: true, run: openRollback },
        ]
      : [{ id: "hand", label: "Hand to agent", disabled: !agent.canHand, note: agent.cannotHand, run: handOrAsk }],
  },
  { id: "gate", actions: [{ id: "gate", label: TOOL_NAMES.gate.label, title: TOOL_NAMES.gate.command, mark: gateTask.value && TASK_MARKS[gateTask.value.state], disabled: busy.value !== null, run: () => void runGate() }] },
  { id: "stamp", actions: [{ id: "stamp", label: TOOL_NAMES.stamp.label, title: TOOL_NAMES.stamp.command, mark: stampTask.value && TASK_MARKS[stampTask.value.state], disabled: busy.value !== null, run: () => void stamp() }] },
  ...(props.mode === "edit" ? [] : [{ id: "tint" as const, actions: [{ id: "tint", label: TOOL_NAMES.tint.label, title: TINT_TITLE, pressed: tint.value.on, disabled: tex.value, note: tex.value ? TINT_BLOCKED : null, run: () => void toggleTint(props.draft) }] }]),
  ...(props.carry ? [{ id: "carry" as const, actions: [{ id: "carry", label: "Carry…", disabled: !!props.carryBlocked, note: props.carryBlocked, run: props.carry }] }] : []),
]);
const items = ref<HTMLElement[]>([]);
const { row, inMenu, measuring } = useOneRow(all, {
  bar,
  items,
  keyOf: (tool) => [tool.id, bound.value, ...tool.actions.flatMap((action) => [action.label, action.mark?.icon, action.note])].join(" "),
  forced: () => !props.fits || Boolean(props.references),
  lost: () => (more.value ? more.value.focus() : tools().at(-1)!.focus()),
});
// A form left open as its tool went to the menu must not open by itself when the tool comes back.
watch(row, (shown) => {
  if (!shown.some((tool) => tool.id === "revise")) revising.value = false;
  if (!shown.some((tool) => tool.id === "hand")) menuOpen.value = false;
});
const split = computed<MenuAction[]>(() => (props.fits ? [] : [{ id: "split", label: "⫼ Side by side", pressed: props.mode === "split", disabled: true, note: held.value ? null : NEEDS_WIDTH, said: held.value ? HELD_ID : undefined }]));
const noteUnderMenu = computed(() => menuOpen.value || (Boolean(more.value?.open) && inMenu.value.some((tool) => tool.id === "hand")));
const rest = computed(() => [...split.value, ...inMenu.value.flatMap((tool) => tool.actions), ...references.action.value]);

function taskOf(stage: string, id: string): StepTask | null {
  return props.entry?.stages.find((found) => found.id === stage)?.tasks.find((task) => task.id === id) ?? null;
}

function edit(next: Mode, event: MouseEvent): void {
  if (held.value) return;
  if (next === "edit") props.editInView?.(event);
  emit("mode", next);
}

function tools(): HTMLElement[] {
  return [...bar.value!.querySelectorAll<HTMLElement>("[data-tool]")];
}

// One tool in the tab order; the arrows move along the bar.
function roving(): void {
  current = Math.min(current, tools().length - 1);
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

async function runGate(): Promise<void> {
  busy.value = "gate";
  const { draft, expect } = props;
  try {
    const answer = await gate(draft);
    outcomes.check(draft, answer, expect, log.payload(answer, false));
    emit("changed");
  } catch (error) {
    outcomes.refused(draft, error, expect, log.refused("draft gate", error, false));
  } finally {
    busy.value = null;
  }
}

async function stamp(): Promise<void> {
  busy.value = "stamp";
  const { draft, expect } = props;
  try {
    const result = await confirmThen("/api/draft/dossier/stamp", { draft }, { action: "Stamp", open: false });
    if (!result) return;
    outcomes.say(draft, { state: "ok", text: String(result.payload.said), expect, entry: log.last!.id, unknown: [] });
    emit("changed");
  } catch (error) {
    outcomes.refused(draft, error, expect, log.last!.id);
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

// A ref inside v-for would be a list; there is at most one such menu.
function keepMenu(found: unknown): void {
  menuButton.value = found as InstanceType<typeof Button> | null;
}

function openRollback(): void {
  rollbackLoaded.value = true;
  shell.rollbackOpen = true;
}

function focusMenu(): void {
  if (menuButton.value) (menuButton.value.$el as HTMLElement).focus();
  else more.value?.focus();
}

onMounted(roving);
onUpdated(roving);
</script>

<template>
  <div class="flex flex-col gap-1">
    <div ref="bar" role="toolbar" aria-label="Draft" class="flex min-w-0 items-center gap-1" @keydown="onKeydown" @focusin="onFocusin">
      <div role="group" aria-label="View" class="me-2 flex shrink-0">
        <ToggleButton v-if="fits" data-tool data-mode="split" v-bind="shut" class="rounded-e-none focus-visible:z-10 aria-disabled:opacity-50" :pressed="mode === 'split'" @click="edit('split', $event)">⫼ Side by side</ToggleButton>
        <ToggleButton data-tool :class="['rounded-none border-e-0 focus-visible:z-10', fits ? 'border-s-0' : 'rounded-s-md']" data-mode="read" :pressed="mode === 'read'" @click="emit('mode', 'read')">Read</ToggleButton>
        <ToggleButton data-tool data-mode="edit" v-bind="shut" class="rounded-s-none focus-visible:z-10 aria-disabled:opacity-50" :pressed="mode === 'edit'" @click="edit('edit', $event)">Edit</ToggleButton>
      </div>
      <div v-for="tool in row" :key="tool.id" ref="items" :data-tool-id="tool.id" class="flex shrink-0 items-center gap-1 whitespace-nowrap">
        <template v-if="tool.id === 'revise'">
          <Popover v-model:open="revising">
            <PopoverTrigger as-child>
              <Button data-tool data-revise size="sm" variant="outline" class="disabled:pointer-events-auto" :disabled="dirty" :title="dirty ? SAVE_FIRST : undefined" :aria-describedby="dirty ? 'revise-blocked' : undefined">Revise…</Button>
            </PopoverTrigger>
            <PopoverContent align="start" :collision-padding="16" aria-label="Revise this draft" class="w-[min(26rem,calc(100vw-2rem))] p-4 text-sm">
              <ReviseForm :draft="draft" @done="revising = false" />
            </PopoverContent>
          </Popover>
          <span v-if="dirty" id="revise-blocked" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</span>
        </template>
        <Popover v-else-if="tool.id === 'hand' && writes" v-model:open="menuOpen">
          <PopoverTrigger as-child>
            <Button :ref="keepMenu" data-tool data-agent-menu size="sm" variant="outline">Agent writes<ChevronDown aria-hidden="true" /></Button>
          </PopoverTrigger>
          <PopoverContent align="end" class="flex w-48 flex-col gap-1 p-1" @close-auto-focus="menuClosed">
            <Button variant="ghost" size="sm" class="justify-start" data-take-back @click="takeBack">Take back</Button>
            <Button variant="ghost" size="sm" class="justify-start" data-roll-back @click="askRollback">Roll back…</Button>
          </PopoverContent>
        </Popover>
        <template v-else-if="tool.id === 'hand'">
          <Button data-tool data-hand size="sm" variant="outline" :disabled="!agent.canHand" :aria-describedby="agent.cannotHand ? 'hand-waits' : undefined" @click="handOrAsk">Hand to agent</Button>
          <span v-if="agent.cannotHand" id="hand-waits" class="text-muted-foreground text-xs">{{ agent.cannotHand }}</span>
          <span v-else-if="bound" data-agent-note class="text-muted-foreground text-xs">The agent writes <DraftName :draft="bound" /></span>
        </template>
        <Button v-else-if="tool.id === 'gate'" data-tool data-gate size="sm" variant="outline" :title="TOOL_NAMES.gate.command" :aria-busy="busy === 'gate' || undefined" :disabled="busy !== null" @click="runGate">
          {{ TOOL_NAMES.gate.label }}<template v-if="gateTask"><span aria-hidden="true">{{ TASK_MARKS[gateTask.state].icon }}</span><span class="sr-only">, {{ TASK_MARKS[gateTask.state].words }}</span></template>
        </Button>
        <Button v-else-if="tool.id === 'stamp'" data-tool data-stamp size="sm" variant="outline" :title="TOOL_NAMES.stamp.command" :aria-busy="busy === 'stamp' || undefined" :disabled="busy !== null" @click="stamp">
          {{ TOOL_NAMES.stamp.label }}<template v-if="stampTask"><span aria-hidden="true">{{ TASK_MARKS[stampTask.state].icon }}</span><span class="sr-only">, {{ TASK_MARKS[stampTask.state].words }}</span></template>
        </Button>
        <template v-else-if="tool.id === 'tint'">
          <ToggleButton
            data-tool
            data-tint
            :pressed="tint.on"
            :aria-disabled="tex || undefined"
            :aria-describedby="tex ? 'tint-blocked' : undefined"
            :title="tex ? `${TINT_BLOCKED} · ${TOOL_NAMES.tint.command}` : TINT_TITLE"
            :class="tex && 'opacity-50'"
            @click="tex || toggleTint(draft)"
          >{{ TOOL_NAMES.tint.label }}</ToggleButton>
          <span v-if="tex" id="tint-blocked" class="text-muted-foreground text-xs">{{ TINT_BLOCKED }}</span>
        </template>
        <template v-else>
          <Button data-tool data-carry size="sm" variant="outline" :aria-disabled="carryBlocked ? true : undefined" :aria-describedby="carryBlocked ? 'carry-blocked' : undefined" :class="carryBlocked && 'opacity-50'" @click="carryBlocked || carry!()">Carry…</Button>
          <span v-if="carryBlocked" id="carry-blocked" class="text-muted-foreground text-xs">{{ carryBlocked }}</span>
        </template>
      </div>
      <MoreMenu v-if="rest.length || measuring" ref="more" :actions="rest" :pending="references.pending.value">
        <p v-if="bound && !writes && inMenu.some((tool) => tool.id === 'hand')" data-agent-note class="text-muted-foreground px-3 pb-1 text-xs">The agent writes <DraftName :draft="bound" /></p>
        <template #form="{ done }"><ReviseForm :draft="draft" @done="done" /></template>
      </MoreMenu>
    </div>
    <HeldNote v-if="held" :class="noteUnderMenu && 'invisible'" :draft="draft" :name="name" />
    <AuthorToggles v-if="namesPeople(tint) && tint.on && mode !== 'edit'" :draft="draft" />
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p v-if="tint.problem" data-tint-problem role="alert" class="text-destructive text-sm">{{ tint.problem }}</p>
    <HandMoveDialog v-model:open="moving" v-model:unsaved="unsaved" :draft="draft" :bound="bound" @confirm="hand" @saved="handOrAsk" />
    <RollbackDialog v-if="rollbackLoaded" v-model:open="shell.rollbackOpen" @closed="focusMenu" />
  </div>
</template>
