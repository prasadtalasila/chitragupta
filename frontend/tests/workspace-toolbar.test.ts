import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import AgentGrant from "@/agent/AgentGrant.vue";
import DraftTree from "@/landing/DraftTree.vue";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import type { Mode } from "@/workspace/modes";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding, buttonNamed, FAILING, FAILING_TITLE, PASSING, PASSING_TITLE, posted, served } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { LIST } from "./landing-data";
import { treeItem } from "./landing-dom";
import { stepsEntry } from "./steps-data";

const UNKNOWN_GATE = { command: "c", version: "1", notes: [], verb: "draft gate", problem: null, files: [{ path: PASSING, ok: false, citations: 2, unknown: [{ line: 4, citekey: "sample_dt_sync_2023", status: null }], outside: null }] };

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

async function toolbar(props: { mode?: Mode; fits?: boolean; entry?: StepsEntry | null } = {}, bound: string | null = null) {
  const mode = vi.fn();
  const changed = vi.fn();
  await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, entry: null, ...props, onMode: mode, onChanged: changed });
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, binding: bound ? binding(bound) : null } });
  await settle();
  return { mode, changed, agent };
}

function tools(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>("[data-tool]")];
}

function key(target: Element, name: string): void {
  target.dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true }));
}

describe("the draft's toolbar", () => {
  it("switches the view, marking the one shown, and offers Side by side only where two halves fit", async () => {
    const { mode } = await toolbar({ mode: "edit" });
    expect(document.querySelector('[role="toolbar"]')?.getAttribute("aria-label")).toBe("Draft");
    expect(tools().map((found) => found.textContent?.replace(/\s+/g, " ").trim())).toEqual(["⫼ Side by side", "Read", "Edit", "Gate", "Stamp", "Hand to agent"]);
    expect(document.querySelector('[data-mode="edit"]')?.getAttribute("aria-pressed")).toBe("true");
    expect([...document.querySelectorAll('[data-mode][data-variant="default"]')].map((found) => found.getAttribute("data-mode"))).toEqual(["edit"]);
    (document.querySelector('[data-mode="split"]') as HTMLElement).click();
    (document.querySelector('[data-mode="read"]') as HTMLElement).click();
    (document.querySelector('[data-mode="edit"]') as HTMLElement).click();
    expect(mode.mock.calls).toEqual([["split"], ["read"], ["edit"]]);
    unmountAll();
    const narrow = await toolbar({ fits: false });
    const split = document.querySelector<HTMLElement>('[data-mode="split"]')!;
    expect(split.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(split.getAttribute("aria-describedby")!)?.textContent).toBe("Needs more width");
    split.click();
    expect(narrow.mode).not.toHaveBeenCalled();
  });

  it("keeps one tool in the tab order and moves along the bar by arrow, Home and End", async () => {
    await toolbar();
    expect(tools().map((found) => found.tabIndex)).toEqual([0, -1, -1, -1, -1, -1, -1]);
    tools()[0]!.focus();
    key(tools()[0]!, "ArrowRight");
    expect(document.activeElement).toBe(tools()[1]);
    key(tools()[1]!, "End");
    expect(document.activeElement).toBe(tools()[6]);
    key(tools()[6]!, "ArrowLeft");
    expect(document.activeElement).toBe(tools()[5]);
    key(tools()[5]!, "Home");
    expect(document.activeElement).toBe(tools()[0]);
    key(tools()[0]!, "x");
    key(document.querySelector('[role="toolbar"]')!, "ArrowRight");
    expect(document.activeElement).toBe(tools()[0]);
    tools()[3]!.focus();
    expect(tools().map((found) => found.tabIndex)).toEqual([-1, -1, -1, 0, -1, -1, -1]);
    document.querySelector('[role="toolbar"] [role="group"]')!.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    expect(tools()[3]!.tabIndex).toBe(0);
  });

  it("marks the gate and the stamp as the steps say", async () => {
    await toolbar({ entry: stepsEntry() });
    expect(document.querySelector("[data-gate]")?.textContent?.trim()).toBe("Gate?, unknown");
    expect(document.querySelector("[data-stamp]")?.textContent?.trim()).toBe("Stamp○, pending");
  });

  it("gates the draft into the console, says the draft changed so its steps and marks are read again, and logs a refusal", async () => {
    const fetcher = served({ "/api/draft/gate?draft=content%2Fdrafts%2Ftwin-basics%2Fch-staleness.md": [{ status: 200, body: UNKNOWN_GATE }, { status: 500, body: { detail: "boom" } }] });
    const { changed } = await toolbar();
    (document.querySelector("[data-gate]") as HTMLElement).click();
    await settle();
    expect(changed).toHaveBeenCalledOnce();
    expect(useConsoleStore().last).toMatchObject({ command: "c", failed: false });
    (document.querySelector("[data-gate]") as HTMLElement).click();
    await settle();
    expect(changed).toHaveBeenCalledOnce();
    expect(useConsoleStore().last).toMatchObject({ title: "draft gate", failed: true });
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/gate"))).toHaveLength(2);
  });

  it("hands an unwritten draft to the agent, and says a refusal", async () => {
    const scopes = [{ status: 409, body: { detail: "This draft is open for writing in another tab" } }, { status: 200, body: { scope: "draft" } }];
    const fetcher = vi.fn(async (path: string) => {
      const answer = path === "/api/agent/scope" ? scopes.shift()! : { status: 200, body: path.startsWith("/api/draft/text") ? { draft: PASSING, text: "# T\n\nText.\n", expect: "e".repeat(64) } : path === "/api/draft/dossier/list" ? LIST : { scope: "read" } };
      return { ok: answer.status < 300, status: answer.status, json: () => Promise.resolve(answer.body) };
    });
    vi.stubGlobal("fetch", fetcher);
    await toolbar();
    buttonNamed("Hand to agent").click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("another tab");
    buttonNamed("Hand to agent").click();
    await settle();
    expect(document.querySelector('[role="alert"]')).toBeNull();
    expect(posted(fetcher, "/api/agent/scope").map((body) => (body as { draft: string }).draft)).toEqual([PASSING, PASSING]);
  });

  it("says which draft the agent writes, and moves the grant only after a confirmation naming both", async () => {
    const fetcher = served();
    await toolbar({}, FAILING);
    await vi.waitFor(() => expect(document.querySelector("[data-agent-note]")?.textContent).toBe(`The agent writes ${FAILING_TITLE}`));
    buttonNamed("Hand to agent").click();
    await settle();
    const dialog = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(dialog.textContent).toContain(`The agent writes ${FAILING_TITLE} now. It will write ${PASSING_TITLE} instead`);
    buttonNamed("Cancel").click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([]);
    buttonNamed("Hand to agent").click();
    await settle();
    (document.querySelector("[data-move-grant]") as HTMLElement).click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([{ tab: useAgentStore().tab, draft: PASSING }]);
  });

  it("holds Take back and Roll back in the agent's menu on the draft it writes", async () => {
    const fetcher = served();
    await toolbar({}, PASSING);
    expect(buttonNamed("Hand to agent")).toBeUndefined();
    (document.querySelector("[data-agent-menu]") as HTMLElement).click();
    await settle();
    (document.querySelector("[data-take-back]") as HTMLElement).click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([{ tab: useAgentStore().tab, draft: null }]);
    expect(document.querySelector('[data-slot="popover-content"]')).toBeNull();
  });

  it("opens Roll back from the agent's menu once the menu has closed, and gives focus back to the menu", async () => {
    served();
    await toolbar({}, PASSING);
    (document.querySelector("[data-agent-menu]") as HTMLElement).click();
    await settle();
    (document.querySelector("[data-roll-back]") as HTMLElement).click();
    await settle();
    await settle();
    expect(useShellStore().rollbackOpen).toBe(true);
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("Roll back the draft?");
    buttonNamed("Cancel").click();
    await settle();
    await settle();
    expect(document.activeElement).toBe(document.querySelector("[data-agent-menu]"));
  });

  it("says a refused Take back under the Agent's header", async () => {
    served({ "/api/agent/scope": [{ status: 409, body: { detail: "the agent is still working" } }] });
    const { agent } = await toolbar({}, PASSING);
    (document.querySelector("[data-agent-menu]") as HTMLElement).click();
    await settle();
    (document.querySelector("[data-take-back]") as HTMLElement).click();
    await settle();
    expect(agent.scopeNotice).toBe("the agent is still working");
  });

  it("opens a draft from the tree, folds a group from the keyboard, and keeps the fold when the list loads again", async () => {
    const opened = vi.fn();
    const entries = ref<DossierEntry[]>([]);
    await mountWithApp({ setup: () => () => h(DraftTree, { entries: entries.value, label: "Drafts", onOpen: opened }) });
    entries.value = LIST.dossiers.filter((entry) => entry.draft !== null);
    await settle();
    treeItem(PASSING_TITLE).click();
    await settle();
    expect(opened).toHaveBeenCalledWith(PASSING, PASSING_TITLE);
    const group = document.querySelector<HTMLElement>('[role="treeitem"][aria-expanded="true"]')!;
    group.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(group.getAttribute("aria-expanded")).toBe("false");
    const expanded = () => document.querySelectorAll('[role="treeitem"][aria-expanded="true"]').length;
    const before = expanded();
    entries.value = [...entries.value];
    await settle();
    expect(expanded()).toBe(before);
  });

  it("disables Hand to agent with no session", async () => {
    served();
    await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, entry: null });
    expect(buttonNamed("Hand to agent").disabled).toBe(true);
  });
});

describe("the Agent pane's grant", () => {
  it("says the agent reads only, or names the draft it writes with the gate's mark and a link, and shows a refused choice", async () => {
    served();
    await mountWithApp(AgentGrant);
    const agent = useAgentStore();
    const grant = () => document.querySelector("[data-agent-grant]") as HTMLElement;
    expect(grant().textContent?.trim()).toBe("Reads only");
    for (const [gate, said, mark] of [["pass", "the citation check passes", "pass"], ["fail", "the citation check fails", "fail"], ["unchecked", "not checked yet", null]] as const) {
      agent.$patch({ session: { ...SESSION, binding: binding(PASSING, { gate }) } });
      await settle();
      expect(grant().textContent).toContain(`Writes: ${PASSING_TITLE}`);
      expect(grant().textContent).toContain(said);
      expect(grant().querySelector("[data-gate]")?.getAttribute("data-gate") ?? null).toBe(mark);
    }
    expect(grant().querySelector("a")?.getAttribute("href")).toBe("#/drafts/twin-basics/ch-staleness");
    agent.scopeNotice = "The agent is still working.";
    await settle();
    expect(grant().querySelector('[role="alert"]')?.textContent).toBe("The agent is still working.");
    buttonNamed("Dismiss").click();
    await settle();
    expect(agent.scopeNotice).toBeNull();
  });
});

describe("the toolbar's Hand to agent on a new draft", () => {
  function plan(text: string, files: Record<string, string | null>): ReturnType<typeof vi.fn> {
    const fetcher = vi.fn(async (path: string) => {
      const url = new URL(path, "http://x");
      const body = (value: unknown, status = 200) => ({ ok: status < 300, status, json: () => Promise.resolve(value) });
      if (url.pathname === "/api/draft/text") return body({ draft: PASSING, text, expect: "e".repeat(64) });
      if (url.pathname === "/api/draft/dossier/file") {
        const found = files[url.searchParams.get("name")!];
        return found == null ? body({ detail: "none" }, 404) : body({ draft: PASSING, name: url.searchParams.get("name"), text: found, expect: "e".repeat(64), editable: true });
      }
      return body({ scope: "draft" });
    });
    vi.stubGlobal("fetch", fetcher);
    return fetcher;
  }

  async function handed(text: string, files: Record<string, string | null>): Promise<string> {
    plan(text, files);
    const { agent } = await toolbar();
    buttonNamed("Hand to agent").click();
    await settle();
    return agent.draftText;
  }

  it("fills the request of a title-only draft, with its topic", async () => {
    expect(await handed("# T\n", { "scope.md": "- genre: thesis-chapter\n", "steering.md": "- Topic: twins (2026-12-13)\n" })).toBe(`Start a Thesis chapter in ${PASSING} with the thesis-chapter-writer skill. Topic: twins.`);
  });

  it("leaves out the topic sentence when the dossier records none", async () => {
    expect(await handed("# T\n", { "scope.md": "- genre: survey\n", "steering.md": null })).toBe(`Start a Survey in ${PASSING} with the survey-writer skill.`);
  });

  it("fills nothing for a draft with prose, an unknown genre or an unreadable scope", async () => {
    expect(await handed("# T\n\nText.\n", { "scope.md": "- genre: survey\n" })).toBe("");
    expect(document.querySelector('[role="alert"]')).toBeNull();
    unmountAll();
    expect(await handed("# T\n", { "scope.md": "- genre: other\n" })).toBe("");
    unmountAll();
    expect(await handed("# T\n", { "scope.md": null })).toBe("");
  });
});
