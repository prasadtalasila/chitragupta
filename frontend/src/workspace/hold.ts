import { useEventListener } from "@vueuse/core";
import { computed, watch } from "vue";

import { HOLD_KEY } from "@/agent/tab";
import { useAgentStore } from "@/stores/agent";
import { useHoldsStore } from "@/stores/holds";
import { useShellStore } from "@/stores/shell";

import type { Mode } from "./modes";

const EVERY = 2000;
// The line that says why Edit is off; each control it is off for is described by it.
export const HELD_ID = "draft-held";

function reasonOf(elsewhere: boolean, name: string | null): string {
  const tab = elsewhere ? " from another tab" : "";
  const back = elsewhere ? "back there" : "back";
  if (name === null) return `The agent is writing this draft${tab}. Take it ${back} to edit it.`;
  return `The agent may change ${name} while it writes this draft${tab}. Take the draft ${back} to edit it.`;
}

// The one place that decides whether a draft and its dossier's files may be edited: while the agent holds the draft,
// between turns too, every page of them shows Read.
export function useHold(draft: () => string | null) {
  const agent = useAgentStore();
  const holds = useHoldsStore();
  const shell = useShellStore();
  const mine = computed(() => draft() !== null && agent.holding === draft());
  const elsewhere = computed(() => holds.elsewhere[draft() ?? ""]);
  const held = computed(() => mine.value || elsewhere.value === true);
  // Until it is, a page asked for in Edit waits: it would open an editor only to take it down.
  const known = computed(() => mine.value || elsewhere.value !== undefined);
  // On a reload the server's answer comes before this tab's own session, which is the likelier holder.
  const why = (name: string | null = null) => (held.value ? reasonOf(!mine.value && agent.session !== null, name) : null);
  return {
    mine,
    held,
    known,
    why,
    mode: (asked: Mode): Mode => (held.value ? "read" : asked),
    tell: (name: string | null = null) => void (shell.toast = { text: why(name)! }),
  };
}

// `ask` every two seconds while `on` and the page is in view, one answer at a time.
export function useEvery(on: () => boolean, ask: () => Promise<unknown>): void {
  let asking = false;
  async function tick(): Promise<void> {
    if (asking || document.visibilityState !== "visible") return;
    asking = true;
    await ask();
    asking = false;
  }
  watch(
    on,
    (now, _, cleanup) => {
      if (!now) return;
      const timer = setInterval(() => void tick(), EVERY);
      cleanup(() => clearInterval(timer));
    },
    { immediate: true },
  );
}

// Learns of a hold by another tab: on coming back to this one, when any tab of this browser hands over or takes back,
// and, while it lasts, every two seconds. `first`: asked when the draft opens too, where the page does not read it.
export function useHoldWatch(draft: () => string | null, first = true): void {
  const agent = useAgentStore();
  const holds = useHoldsStore();

  async function look(): Promise<void> {
    const found = draft();
    if (found) await holds.read(found).catch(() => undefined);
  }

  if (first) watch(draft, look, { immediate: true });
  useEventListener(window, "focus", look);
  useEventListener(window, "storage", (event: StorageEvent) => event.key === HOLD_KEY && void look());
  // Only this tab's own session says that its hold is over. Where another tab took the session, the draft counts as
  // held until the server answers.
  watch(
    () => agent.holding,
    (_, before) => {
      if (!before) return;
      const lost = agent.superseded || agent.session === null;
      holds.elsewhere[before] = lost;
      if (lost) void look();
    },
    { flush: "sync" },
  );
  useEvery(() => holds.elsewhere[draft() ?? ""] === true, look);
}
