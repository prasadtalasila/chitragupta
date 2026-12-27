import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { tintOf } from "@/document/tint";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import type { Mode } from "@/workspace/modes";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding, buttonNamed, FAILING, PASSING, posted, served } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { stepsEntry } from "./steps-data";
import { sizeTools } from "./toolbar-dom";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(() => {
  tintOf(PASSING).on = false;
  unmountAll();
  vi.restoreAllMocks();
});

interface Props {
  draft?: string;
  mode?: Mode;
  fits?: boolean;
  entry?: StepsEntry | null;
  carry?: (() => void) | null;
  carryBlocked?: string | null;
  dirty?: boolean;
}

async function narrow(props: Props = {}, bound: string | null = null) {
  sizeTools(0);
  await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: false, entry: null, ...props });
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, binding: bound ? binding(bound) : null } });
  await settle();
}

const bar = () => [...document.querySelectorAll<HTMLElement>("[data-tool]")].map((found) => found.getAttribute("aria-label") ?? found.textContent!.replace(/\s+/g, " ").trim());
const more = () => document.querySelector<HTMLElement>("[data-more]")!;
const content = () => document.querySelector<HTMLElement>('[data-slot="popover-content"]');
const items = () => [...content()!.querySelectorAll<HTMLElement>("button")].map((found) => found.textContent!.replace(/\s+/g, " ").trim());

async function open(): Promise<void> {
  more().click();
  await settle();
}

async function pick(id: string): Promise<void> {
  await open();
  content()!.querySelector<HTMLElement>(`[data-more-item="${id}"]`)!.click();
  await settle();
  await settle();
}

describe("the draft's toolbar where no tool fits beside the view", () => {
  it("is Read, Edit and a menu with the rest, and Side by side only where it fits", async () => {
    served();
    await narrow({ carry: () => undefined, entry: { ...stepsEntry(), stage: "draft" } });
    expect(bar()).toEqual(["Read", "Edit", "More actions"]);
    await open();
    expect(items().map((said) => said.replace(/[?○✓–].*$/, "").trim())).toEqual(["⫼ Side by side", "Revise…", "Hand to agent", "Check citations", "Stamp", "Contributors", "Carry…"]);
    unmountAll();
    await narrow({ fits: true });
    expect(bar()[0]).toBe("⫼ Side by side");
  });

  it.each([null, PASSING])("names every action as the wide toolbar does, with the agent writing %s", async (bound) => {
    served();
    const said = (found: Element) => found.textContent!.replace(/\s+/g, " ").trim();
    const entry: StepsEntry = { ...stepsEntry(), stage: "draft" };
    sizeTools(null);
    await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, carry: () => undefined, entry });
    useAgentStore().$patch({ session: { ...SESSION, binding: bound ? binding(bound) : null } });
    await settle();
    const wide = [...document.querySelectorAll("[data-tool]")].map(said);
    document.querySelector<HTMLElement>("[data-agent-menu]")?.click();
    await settle();
    if (bound) wide.push(...items());
    unmountAll();
    await narrow({ fits: true, carry: () => undefined, entry }, bound);
    const phone = [...document.querySelectorAll("[data-tool]:not([data-more])")].map(said);
    await open();
    phone.push(...items(), ...(bound ? [said(content()!.querySelector("p")!)] : []));
    expect(phone.sort()).toEqual(wide.sort());
  });

  it.each([0, null])("puts the note under the toolbar out of sight while a menu that holds its Take back lies over it, with room for %s tools", async (tools) => {
    served();
    await narrow({ fits: tools === null }, PASSING);
    sizeTools(tools);
    if (tools === null) {
      unmountAll();
      await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, entry: null });
      useAgentStore().$patch({ session: { ...SESSION, binding: binding(PASSING) } });
      await settle();
    }
    const hidden = () => document.querySelector("[data-held]")!.closest(".invisible") !== null;
    const menu = document.querySelector<HTMLElement>(tools === null ? "[data-agent-menu]" : "[data-more]")!;
    expect(hidden()).toBe(false);
    menu.click();
    await settle();
    expect([hidden(), items().includes("Take back")]).toEqual([true, true]);
    menu.click();
    await settle();
    expect(hidden()).toBe(false);
  });

  it("asks for the tint from the menu, marks it there while on, leaves it out in Edit and disables it for a .tex draft", async () => {
    const fetcher = served();
    await narrow();
    await pick("tint");
    expect(fetcher.mock.calls.some(([path]) => path.startsWith("/api/review/authorship?"))).toBe(true);
    tintOf(PASSING).on = true;
    await settle();
    await open();
    expect(content()!.querySelector('[data-more-item="tint"]')?.getAttribute("data-variant")).toBe("default");
    unmountAll();
    await narrow({ mode: "edit" });
    await open();
    expect(content()!.querySelector('[data-more-item="tint"]')).toBeNull();
    unmountAll();
    await narrow({ draft: "content/drafts/x/y.tex" });
    await open();
    expect(content()!.querySelector<HTMLButtonElement>('[data-more-item="tint"]')?.disabled).toBe(true);
    expect(content()!.textContent).toContain("Markdown drafts only");
  });

  it("carries once the menu has closed, gives focus back to the menu, and says what blocks a carry or a revision", async () => {
    served();
    const carry = vi.fn();
    await narrow({ carry });
    await pick("carry");
    expect(carry).toHaveBeenCalledOnce();
    expect(content()).toBeNull();
    expect(document.activeElement).toBe(more());
    unmountAll();
    await narrow({ carry, carryBlocked: "Save first", dirty: true, entry: { ...stepsEntry(), stage: "draft" } });
    await open();
    for (const id of ["carry", "revise"]) expect(content()!.querySelector<HTMLButtonElement>(`[data-more-item="${id}"]`)?.disabled).toBe(true);
    expect(content()!.textContent).toContain("Save first: the agent reads the saved file");
  });

  it("opens the Revise form in the menu's place, and the menu again after it", async () => {
    served();
    await narrow({ entry: { ...stepsEntry(), stage: "draft" } });
    await pick("revise");
    await vi.dynamicImportSettled();
    await settle();
    expect(content()!.querySelector("[data-revise-form]")).not.toBeNull();
    const words = content()!.querySelector<HTMLTextAreaElement>("[data-revise-words]")!;
    words.value = "Shorten it.";
    words.dispatchEvent(new Event("input"));
    await settle();
    content()!.querySelector<HTMLElement>("[data-revise-add]")!.click();
    await settle();
    await settle();
    expect(content()).toBeNull();
    await open();
    expect(content()!.querySelector("[data-revise-form]")).toBeNull();
  });

  it("takes the draft back, or rolls it back with focus returned to the menu", async () => {
    const fetcher = served();
    await narrow({}, PASSING);
    await pick("roll-back");
    expect(useShellStore().rollbackOpen).toBe(true);
    await vi.waitFor(() => expect(document.querySelector('[role="dialog"]')?.textContent).toContain("Roll back the draft?"));
    buttonNamed("Cancel").click();
    await settle();
    await settle();
    expect(document.activeElement).toBe(more());
    await pick("take-back");
    expect(posted(fetcher, "/api/agent/scope")).toEqual([{ tab: useAgentStore().tab, draft: null }]);
  });

  it("names the draft the agent writes, and asks before moving it here", async () => {
    served();
    await narrow({}, FAILING);
    await open();
    expect(content()!.querySelector("[data-agent-note]")?.textContent).toContain("The agent writes");
    more().click();
    await settle();
    await pick("hand");
    expect(document.querySelector('[role="dialog"]')).not.toBeNull();
  });
});
