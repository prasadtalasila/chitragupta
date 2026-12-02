import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useAgentStore } from "@/stores/agent";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding, buttonNamed, FAILING, item, menuItems, mountSelector, NEW, openMenu, PASSING, posted, selector, served, trigger } from "./draft-dom";
import { stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});

afterEach(unmountAll);

describe("the draft selector's button", () => {
  it("names a read scope, is not marked unavailable, and is disabled until there is a session", async () => {
    served();
    await mountSelector();
    expect(trigger().disabled).toBe(true);
    useAgentStore().$patch({ session: { ...SESSION } });
    await settle();
    expect(trigger().textContent).toContain("Draft the conversation may write: No draft: reading only");
    expect(trigger().hasAttribute("aria-disabled")).toBe(false);
    expect(trigger().disabled).toBe(false);
  });

  it.each([
    ["unchecked", null, "not gated yet"],
    ["pass", "pass", "the citation gate passes"],
    ["fail", "fail", "the citation gate fails"],
  ] as const)("shows the bound draft's path and its gate mark when %s", async (gate, mark, said) => {
    served();
    await selector(binding(FAILING, { gate }));
    expect(trigger().textContent).toContain(`Draft the conversation may write: ${FAILING}, ${said}`);
    expect(trigger().textContent).not.toContain("draft:");
    expect(trigger().querySelector("[data-gate]")?.getAttribute("data-gate") ?? null).toBe(mark);
  });
});

describe("the draft selector's menu", () => {
  it("lists reading only and each listed draft, with reading only chosen, and no Roll back", async () => {
    const fetcher = served();
    await selector();
    await openMenu();
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/draft/dossier/list"]);
    expect(menuItems().map((found) => found.textContent?.trim())).toEqual(["No draft: reading only", PASSING, FAILING]);
    expect(item("No draft: reading only").getAttribute("aria-checked")).toBe("true");
    expect(document.body.textContent).not.toMatch(/#\d/);
  });

  it("adds a bound draft the list does not hold, checked, and offers Roll back", async () => {
    served();
    await selector(binding(NEW, { new: true, snapshot: null }));
    await openMenu();
    expect(menuItems().map((found) => found.textContent?.trim())).toEqual(["No draft: reading only", PASSING, FAILING, NEW, "Roll back…"]);
    expect(item(NEW).getAttribute("aria-checked")).toBe("true");
  });

  it("holds a bound draft the list already has once", async () => {
    served();
    await selector(binding(PASSING));
    await openMenu();
    expect(menuItems().filter((found) => found.textContent?.trim() === PASSING)).toHaveLength(1);
  });

  it("says when the drafts could not be listed", async () => {
    served({ "/api/draft/dossier/list": [{ status: 500, body: { detail: "no dossiers here" } }] });
    await selector();
    await openMenu();
    expect(document.querySelector('[role="menu"] [role="status"]')?.textContent).toBe("The drafts could not be listed: no dossiers here");
  });

  it("posts a choice once, and nothing for the draft already chosen", async () => {
    const fetcher = served();
    await selector(binding(PASSING));
    await openMenu();
    item(FAILING).click();
    await settle();
    await openMenu();
    item(PASSING).click();
    await settle();
    await openMenu();
    item("No draft: reading only").click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([
      { tab: useAgentStore().tab, draft: FAILING },
      { tab: useAgentStore().tab, draft: null },
    ]);
  });

  it.each([
    [409, "This draft is open for writing in another tab"],
    [422, "`content/drafts/x.txt` is not a draft: a draft's name ends in `.md` or `.tex`."],
  ])("shows the server's %i text until dismissed, and the selector stays", async (status, detail) => {
    served({ "/api/agent/scope": [{ status, body: { detail } }] });
    const agent = await selector();
    await openMenu();
    item(FAILING).click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe(detail);
    expect(agent.session?.binding).toBeNull();
    buttonNamed("Dismiss").click();
    await settle();
    expect(document.querySelector('[role="alert"]')).toBeNull();
  });
});

