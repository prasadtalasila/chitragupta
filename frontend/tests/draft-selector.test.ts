import { afterEach, beforeEach, describe, expect, it } from "vitest";

import DraftSelector from "@/shell/DraftSelector.vue";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import {
  binding,
  buttonNamed,
  FAILING,
  FAILING_TITLE,
  item,
  labelOf,
  menuItems,
  mountSelector,
  NEW,
  openMenu,
  PASSING,
  PASSING_TITLE,
  posted,
  selector,
  served,
  trigger,
} from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});

afterEach(unmountAll);

function listCalls(fetcher: ReturnType<typeof served>): number {
  return fetcher.mock.calls.filter(([path]) => path === "/api/draft/dossier/list").length;
}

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
  ] as const)("shows the bound draft's title, before any opening, and its gate mark when %s", async (gate, mark, said) => {
    const fetcher = served();
    await selector(binding(FAILING, { gate }));
    expect(listCalls(fetcher)).toBe(1);
    expect(trigger().textContent).toContain(`Draft the conversation may write: ${FAILING_TITLE}, ${said}`);
    expect(trigger().querySelector("[title]")?.getAttribute("title")).toBe(FAILING);
    expect(trigger().querySelector("[data-gate]")?.getAttribute("data-gate") ?? null).toBe(mark);
  });

  it("shows a bound draft the list does not hold by its file name", async () => {
    served();
    await selector(binding(NEW, { new: true, snapshot: null }));
    expect(trigger().textContent).toContain("Draft the conversation may write: notes.md");
  });
});

describe("the draft selector's popover", () => {
  it("lists reading only, then each dossier draft as genre, folder and title, with reading only chosen, and no Roll back", async () => {
    const fetcher = served();
    await selector();
    await openMenu();
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/draft/dossier/list"]);
    expect(menuItems().map(labelOf)).toEqual(["No draft: reading only", "Survey", "dt-overview", FAILING_TITLE, "twin-basics", PASSING_TITLE]);
    expect(item("No draft: reading only").getAttribute("aria-pressed")).toBe("true");
    expect(item(FAILING_TITLE).getAttribute("title")).toBe(FAILING);
    expect(document.querySelector('[role="tree"]')?.getAttribute("aria-label")).toBe("Drafts");
    expect(document.body.textContent).not.toMatch(/#\d/);
  });

  it("never adds a bound draft the list does not hold, and offers Roll back", async () => {
    served();
    await selector(binding(NEW, { new: true, snapshot: null }));
    await openMenu();
    expect(menuItems().map(labelOf)).toEqual(["No draft: reading only", "Survey", "dt-overview", FAILING_TITLE, "twin-basics", PASSING_TITLE, "Roll back…"]);
    expect(item("No draft: reading only").getAttribute("aria-pressed")).toBe("false");
  });

  it("marks the bound draft chosen", async () => {
    served();
    await selector(binding(PASSING));
    await openMenu();
    expect(item(PASSING_TITLE).getAttribute("aria-selected")).toBe("true");
    expect(item(FAILING_TITLE).getAttribute("aria-selected")).toBe("false");
  });

  it("says when the drafts could not be listed", async () => {
    served({ "/api/draft/dossier/list": [{ status: 500, body: { detail: "no dossiers here" } }] });
    await selector();
    await openMenu();
    expect(document.querySelector('[data-slot="popover-content"] [role="status"]')?.textContent).toBe("The drafts could not be listed: no dossiers here");
  });

  it("posts a choice once, closing the popover, and nothing for the draft already chosen", async () => {
    const fetcher = served();
    await selector(binding(PASSING));
    await openMenu();
    item(FAILING_TITLE).click();
    await settle();
    expect(document.querySelector('[data-slot="popover-content"]')).toBeNull();
    await openMenu();
    item(PASSING_TITLE).click();
    await settle();
    await openMenu();
    item("No draft: reading only").click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([
      { tab: useAgentStore().tab, draft: FAILING },
      { tab: useAgentStore().tab, draft: null },
    ]);
  });

  it("chooses a draft from the keyboard, and folds a genre with Enter", async () => {
    const fetcher = served();
    await selector();
    await openMenu();
    item(FAILING_TITLE).dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([{ tab: useAgentStore().tab, draft: FAILING }]);
    await openMenu();
    item("Survey").dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(item("Survey").getAttribute("aria-expanded")).toBe("false");
    expect(item(FAILING_TITLE)).toBeUndefined();
  });

  it.each([
    [409, "This draft is open for writing in another tab"],
    [422, "`content/drafts/x.txt` is not a draft: a draft's name ends in `.md` or `.tex`."],
  ])("shows the server's %i text until dismissed, and the selector stays", async (status, detail) => {
    served({ "/api/agent/scope": [{ status, body: { detail } }] });
    const agent = await selector();
    await openMenu();
    item(FAILING_TITLE).click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe(detail);
    expect(agent.session?.binding).toBeNull();
    buttonNamed("Dismiss").click();
    await settle();
    expect(document.querySelector('[role="alert"]')).toBeNull();
  });
});

describe("the draft selector drawn in place", () => {
  async function inline(bound: ReturnType<typeof binding> | null = null) {
    const fetcher = served();
    await mountWithApp(DraftSelector, { inline: true });
    useAgentStore().$patch({ session: { ...SESSION, scope: bound ? `draft:${bound.draft}` : "read", binding: bound } });
    await settle();
    return fetcher;
  }

  function rows(): string[] {
    return [...document.querySelectorAll<HTMLElement>('section[aria-label="Draft the conversation may write"] :is(button, [role="treeitem"])')].map(labelOf);
  }

  it("lists the choices with no button to open them, and binds one", async () => {
    const fetcher = await inline();
    expect(document.querySelector('[data-slot="popover-trigger"]')).toBeNull();
    expect(rows()).toEqual(["No draft: reading only", "Survey", "dt-overview", FAILING_TITLE, "twin-basics", PASSING_TITLE]);
    [...document.querySelectorAll<HTMLElement>('[role="treeitem"]')].find((found) => labelOf(found) === PASSING_TITLE)!.click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([{ tab: useAgentStore().tab, draft: PASSING }]);
  });

  it("opens the rollback dialog at once, and returns focus to Roll back", async () => {
    await inline(binding(PASSING));
    buttonNamed("Roll back…").click();
    await settle();
    await settle();
    expect(useShellStore().rollbackOpen).toBe(true);
    buttonNamed("Cancel").click();
    await settle();
    await settle();
    expect(document.activeElement).toBe(buttonNamed("Roll back…"));
  });
});
