import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding, buttonNamed, FAILING, NEW, openDialog, PASSING, posted, selector, served, trigger } from "./draft-dom";
import { stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});

afterEach(unmountAll);

describe("the agent store's choices", () => {
  it("posts one choice at a time, clearing the last refusal", async () => {
    let release!: () => void;
    const fetcher = vi.fn(() => new Promise((done) => void (release = () => done({ ok: true, status: 200, json: () => Promise.resolve({ scope: "read" }) }))));
    vi.stubGlobal("fetch", fetcher);
    const agent = await selector(null, { scopeNotice: "earlier" });
    const first = agent.bind(PASSING);
    await agent.bind(FAILING);
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(agent.scopeNotice).toBeNull();
    release();
    await first;
    expect(agent.choosing).toBe(false);
    expect(useConsoleStore().last).toMatchObject({ command: null, title: `webapp: Hand ${PASSING} to the agent`, text: "Scope: read", failed: false });
  });

  it("clears the last refusal when a hand-over goes through claim", async () => {
    served({ "/api/agent/scope": [{ status: 409, body: { detail: "the agent is still working" } }, { status: 200, body: { scope: "read" } }] });
    const agent = await selector(binding(PASSING));
    await agent.bind(null);
    expect(agent.scopeNotice).not.toBeNull();
    await expect(agent.claim(FAILING)).resolves.toBeNull();
    expect(agent.scopeNotice).toBeNull();
  });

  it("names Take back and a refused hand-over as the webapp's own, with no command", async () => {
    served({ "/api/agent/scope": [{ status: 200, body: { scope: "read" } }, { status: 409, body: { detail: "the agent is still working" } }] });
    const agent = await selector(binding(PASSING));
    await agent.bind(null);
    await expect(agent.claim(FAILING)).resolves.not.toBeNull();
    expect(useConsoleStore().entries.slice(-2).map((entry) => [entry.command, entry.title, entry.text, entry.failed])).toEqual([
      [null, "webapp: Take back", "Scope: read", false],
      [null, `webapp: Hand ${FAILING} to the agent`, "The list could not load (409: the agent is still working).", true],
    ]);
  });

  it("rolls back once at a time, and says why a rollback was refused", async () => {
    let release!: () => void;
    const rolled = { draft: PASSING, restored_from: "a", saved_as: "b", restored: [PASSING], left: [] };
    const fetcher = vi.fn(() => new Promise((done) => void (release = () => done({ ok: true, status: 200, json: () => Promise.resolve(rolled) }))));
    vi.stubGlobal("fetch", fetcher);
    const agent = await selector(binding(PASSING));
    const first = agent.rollBack();
    await expect(agent.rollBack()).resolves.toBe(false);
    release();
    await expect(first).resolves.toBe(true);
    expect((fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/rollback")).toHaveLength(1);
    served({ "/api/agent/rollback": [{ status: 409, body: { detail: "the agent is still working" } }] });
    await expect(agent.rollBack()).resolves.toBe(false);
    expect(agent.rollbackNotice).toBe("the agent is still working");
    expect(useConsoleStore().entries.filter((entry) => entry.title === "webapp: Roll back").map((entry) => entry.failed)).toEqual([false, true]);
    expect(useConsoleStore().entries.find((entry) => entry.title === "webapp: Roll back")!.text).toContain("Restored from: a");
  });
});

describe("the rollback dialog", () => {
  it("opens from Roll back once the menu has closed, naming the draft", async () => {
    served();
    await selector(binding(PASSING));
    await openDialog();
    expect(useShellStore().rollbackOpen).toBe(true);
    const dialog = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(dialog.textContent).toContain("Roll back the draft?");
    expect(dialog.querySelector(`[title="${PASSING}"]`)).not.toBeNull();
    expect(document.querySelector('[data-slot="popover-content"]')).toBeNull();
  });

  it("rolls back and closes, sending focus back to the selector", async () => {
    const rolled = { draft: PASSING, restored_from: "a", saved_as: "b", restored: [PASSING], left: [] };
    const fetcher = served({ "/api/agent/rollback": [{ status: 200, body: rolled }] });
    await selector(binding(PASSING));
    await openDialog();
    buttonNamed("Roll back").click();
    await settle();
    await settle();
    expect(posted(fetcher, "/api/agent/rollback")).toEqual([{ tab: useAgentStore().tab }]);
    expect(useShellStore().rollbackOpen).toBe(false);
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger());
  });

  it("stays open with the server's 409 text, which Cancel clears", async () => {
    const detail = "the agent is still working: wait until no turn runs, no card waits and no background subagent runs";
    served({ "/api/agent/rollback": [{ status: 409, body: { detail } }] });
    const agent = await selector(binding(PASSING));
    await openDialog();
    buttonNamed("Roll back").click();
    await settle();
    expect(document.querySelector('[role="dialog"] [role="alert"]')?.textContent).toBe(detail);
    buttonNamed("Cancel").click();
    await settle();
    await settle();
    expect(useShellStore().rollbackOpen).toBe(false);
    expect(agent.rollbackNotice).toBeNull();
  });

  it.each([
    ["a new draft", binding(NEW, { new: true, snapshot: null }), {}, "nothing to roll back to"],
    ["a turn", binding(PASSING), { running: true }, "A turn is running"],
    ["a card", binding(PASSING), { pending: [{ request: "r1" }] }, "answer it first"],
  ])("is disabled during %s, and says why", async (_, bound, state, why) => {
    const fetcher = served();
    await selector(bound, state);
    await openDialog();
    const roll = buttonNamed("Roll back");
    expect(roll.disabled).toBe(true);
    expect(document.getElementById(roll.getAttribute("aria-describedby") as string)?.textContent).toContain(why);
    roll.click();
    await settle();
    expect(posted(fetcher, "/api/agent/rollback")).toEqual([]);
  });

  it("is disabled once no draft is bound", async () => {
    served();
    const agent = await selector(binding(PASSING));
    await openDialog();
    agent.$patch({ session: { ...SESSION } });
    await settle();
    expect(buttonNamed("Roll back").disabled).toBe(true);
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("No draft is bound now.");
  });

  it("is enabled when the draft existed and the agent is idle", async () => {
    served();
    await selector(binding(PASSING));
    await openDialog();
    expect(buttonNamed("Roll back").disabled).toBe(false);
    expect(buttonNamed("Roll back").hasAttribute("aria-describedby")).toBe(false);
  });
});
