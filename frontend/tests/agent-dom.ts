import { flushPromises } from "@vue/test-utils";
import { vi } from "vitest";
import { nextTick } from "vue";

import { PROMPT_ID } from "@/agent/keys";
import AgentPane from "@/panes/AgentPane.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { mountWithApp } from "./helpers";

export const SESSION = { kind: "session", seq: 1, agent: null, session_id: "0123456789abcdef", harness: "claude", scope: "read", state: "idle", resumed: false, resume: null, binding: null, background: false } as const;

export async function settle() {
  await flushPromises();
  await vi.dynamicImportSettled();
  await flushPromises();
  await nextTick();
}

export function paneText(): string {
  return document.querySelector('[data-pane="agent"]')?.textContent ?? "";
}

export function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll("button")].find(
    (found) => (found.getAttribute("aria-label") ?? found.textContent?.trim()) === name,
  ) as HTMLButtonElement;
}

export function promptBox(): HTMLTextAreaElement {
  return document.getElementById(PROMPT_ID) as HTMLTextAreaElement;
}

export async function pane(state: Record<string, unknown> = {}, link: "connecting" | "connected" | "offline" = "connected") {
  const mounted = await mountWithApp(AgentPane);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION }, ...state });
  useConnectionStore().link = link;
  await settle();
  return { ...mounted, agent };
}

