import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import { LAST_DRAFT, remember } from "@/paper/pick";
import PickPopover from "@/paper/PickPopover.vue";
import ConfirmWrite from "@/authored/ConfirmWrite.vue";
import ToastNote from "@/shell/ToastNote.vue";

import { dossierList } from "./commands-data";
import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { OVERVIEW, settle, stubPage } from "./paper-dom";

const SURVEY = "content/drafts/survey.md";
const NOTES = "content/drafts/notes.md";
const TEXT = "A digital twin mirrors a physical asset.";
const SECTIONS = ["1. Introduction", "2. Keeping the twin true", "3. Gaps"].map((heading, index) => ({
  number: index + 1,
  heading,
  picks: [0, 2, 1][index]!,
  in_outline: true,
  in_draft: true,
}));

function targets(draft: string, fields: Record<string, unknown> = {}) {
  return {
    targets: { draft, dossier: true, outline: "content/dossiers/survey/outline.md", outline_exists: true, draft_exists: true, sections: SECTIONS, ...fields },
    expect: "e".repeat(64),
    undossiered: [NOTES],
  };
}

function picked(fields: Record<string, unknown> = {}) {
  return { draft: SURVEY, outline: "content/dossiers/survey/outline.md", heading: SECTIONS[1]!.heading, section: 2, added: true, skeleton: false, entry: "- x", command: "python -m chitragupta.draft dossier pick --json", notes: [], expect: "f".repeat(64), ...fields };
}

function server(plan: { targets?: (draft: string | null) => unknown; pick?: () => Promise<unknown> } = {}) {
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    if (path === "/api/draft/dossier/list") return answer(dossierList(["survey", "other"]));
    if (path.startsWith("/api/draft/dossier/pick-targets")) {
      const draft = new URL(path, "http://x").searchParams.get("draft");
      const found = plan.targets ? plan.targets(draft) : draft ? targets(draft) : { targets: null, expect: null, undossiered: [NOTES] };
      return found instanceof Promise ? found : answer(found);
    }
    if (path === "/api/draft/dossier/pick") {
      const { draft, heading } = JSON.parse(String(init?.body)) as Record<string, string>;
      return plan.pick ? plan.pick() : answer(picked({ draft, heading }));
    }
    if (path === "/api/confirm") return answer({ title: "Create the dossier?", text: "It creates it.", details: [], choices: null, expect: "c".repeat(64), snapshot: false });
    if (path === "/api/draft/dossier/init") return answer({ payload: { verb: "draft dossier init", command: "c", version: "1", notes: [], dossier: "d", created: ["scope.md"], fingerprinted: true, ledger: "l", style: null, language_set: null }, snapshot: null, gate: null });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function sent(fetcher: ReturnType<typeof server>, path: string): Record<string, unknown>[] {
  return fetcher.mock.calls.filter(([found]) => found === path).map(([, init]) => JSON.parse(String((init as RequestInit).body)));
}

function popover(): HTMLElement {
  return document.querySelector("[data-pick]") as HTMLElement;
}

function buttonIn(name: string): HTMLButtonElement {
  return [...popover().querySelectorAll("button")].find((found) => found.textContent?.trim().startsWith(name)) as HTMLButtonElement;
}

async function opened(at = "/") {
  await mountWithApp({ components: { PickPopover, ToastNote, ConfirmWrite }, template: `<PickPopover citekey="${OVERVIEW}" :index="1" text="${TEXT}" /><ToastNote /><ConfirmWrite />` }, {}, at);
  (document.querySelector('[aria-haspopup="dialog"]') as HTMLButtonElement).click();
  await vi.waitFor(() => expect(popover()?.textContent).toContain("Pick for which draft?"));
  await settle();
}

async function toSections(): Promise<void> {
  buttonIn("Next").click();
  await vi.waitFor(() => expect(buttonIn("◂ Drafts")).toBeTruthy());
}

beforeEach(() => {
  stubPage();
  localStorage.clear();
});

afterEach(unmountAll);

describe("Pick ▾", () => {
  it("asks for the draft, then the section, and files the pick with the passage's digest", async () => {
    const fetcher = server();
    await opened();
    expect(popover().textContent).toContain("Files with no dossier");
    expect(buttonIn("Next").disabled).toBe(true);
    buttonIn("notes.md").click();
    await vi.waitFor(() => expect(popover().querySelector('[role="listbox"]')).not.toBeNull());
    const options = [...popover().querySelectorAll('[role="option"]')];
    expect(options.map((found) => found.getAttribute("aria-selected"))).toEqual(["true", "false", "false"]);
    expect(popover().textContent).toContain("2 picks");
    options[1]!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await settle();
    buttonIn("Pick").click();
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1));
    const body = sent(fetcher, "/api/draft/dossier/pick")[0]!;
    expect(body).toMatchObject({ heading: SECTIONS[1]!.heading, citekey: OVERVIEW, passage: 1, expect: "e".repeat(64) });
    expect(body.digest).toMatch(/^[0-9a-f]{64}$/);
    expect(Object.keys(body)).not.toContain("text");
    await vi.waitFor(() => expect(useShellStore().toast?.text).toContain("Picked into §2"));
    expect(useConsoleStore().last).toMatchObject({ command: "chitragupta draft dossier pick", failed: false });
    expect(useShellStore().picked[`${OVERVIEW}#1`]).toBe("✓ Picked into §2 2. Keeping the twin true");
    expect(localStorage.getItem(LAST_DRAFT)).toBe(String(body.draft));
  });

  it("preselects the screen's draft and its last section, so Enter then Enter picks", async () => {
    remember(SURVEY, SECTIONS[2]!.heading);
    const fetcher = server();
    await opened(`/draft/${SURVEY}`);
    expect(buttonIn(SURVEY.split("/").pop()!).textContent).toContain("last picked into 3. Gaps");
    await toSections();
    const listbox = popover().querySelector('[role="listbox"]') as HTMLElement;
    expect(popover().querySelector('[aria-selected="true"]')?.textContent).toContain("last used");
    expect(popover().querySelector('[aria-selected="true"]')?.textContent).toContain("1 pick");
    listbox.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true }));
    listbox.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    listbox.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    await settle();
    listbox.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    listbox.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1));
    expect(sent(fetcher, "/api/draft/dossier/pick")[0]).toMatchObject({ draft: SURVEY, heading: SECTIONS[2]!.heading });
  });

  it("takes the bound draft when the screen names none, and goes back to the drafts", async () => {
    server();
    await mountWithApp({ components: { PickPopover }, template: `<PickPopover citekey="${OVERVIEW}" :index="1" text="${TEXT}" />` });
    useAgentStore().$patch({ session: { binding: { draft: NOTES, new: false, snapshot: null, gate: "unchecked" } } as never });
    (document.querySelector('[aria-haspopup="dialog"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(buttonIn("notes.md")).toBeTruthy());
    await toSections();
    buttonIn("◂ Drafts").click();
    await settle();
    expect(popover().textContent).toContain("Pick for which draft?");
    popover().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(popover()).toBeNull();
  });

  it("says when the pick creates the outline, and when there is nothing to pick into", async () => {
    server({ targets: (draft) => targets(draft!, { outline_exists: false }) });
    await opened(`/draft/${SURVEY}`);
    await toSections();
    expect(popover().textContent).toContain("No outline.md yet: this pick creates it from the draft's headings.");
    unmountAll();
    server({ targets: (draft) => targets(draft!, { outline_exists: false, draft_exists: false, sections: [] }) });
    await opened(`/draft/${SURVEY}`);
    await toSections();
    expect(popover().textContent).toContain("There is no outline and no draft to build one from.");
    expect(buttonIn("Pick").disabled).toBe(true);
  });

  it("offers to create a dossier, and the pick waits", async () => {
    let made = false;
    const fetcher = server({ targets: (draft) => targets(draft!, { dossier: made }) });
    await opened(`/draft/${NOTES}`);
    await toSections();
    expect(popover().querySelector('[role="alert"]')?.textContent).toContain("No dossier for notes.md.");
    expect(buttonIn("Pick").disabled).toBe(true);
    buttonIn("Create dossier").click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write]")).not.toBeNull());
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] select")).not.toBeNull());
    const select = document.querySelector("[data-confirm-write] select") as HTMLSelectElement;
    select.value = "survey";
    select.dispatchEvent(new Event("change"));
    await vi.waitFor(() => expect((document.querySelector("[data-confirm-go]") as HTMLButtonElement).disabled).toBe(false), { timeout: 2000 });
    made = true;
    (document.querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(popover().querySelector('[role="alert"]')).toBeNull());
    expect(sent(fetcher, "/api/draft/dossier/init")[0]).toMatchObject({ draft: NOTES, genre: "survey" });
  });

  it("says a duplicate, a refusal and a list that would not load", async () => {
    server({ pick: () => answer(picked({ added: false })) });
    await opened(`/draft/${SURVEY}`);
    await toSections();
    buttonIn("Pick").click();
    await vi.waitFor(() => expect(useShellStore().picked[`${OVERVIEW}#1`]).toBe("Already picked under §2: nothing added"));
    expect(useShellStore().toast?.text).toBe("Already picked under §2: nothing added");
    unmountAll();
    const refused = { refusal: { reason: "conflict", message: "This changed after you confirmed it.", exit_code: 1 } };
    server({ pick: () => answer(refused, 409) });
    await opened(`/draft/${SURVEY}`);
    await toSections();
    buttonIn("Pick").click();
    await vi.waitFor(() => expect(popover().querySelector('[role="alert"]')?.textContent).toContain("This changed after you confirmed it."));
    unmountAll();
    server({ targets: () => Promise.reject(new TypeError("network")) as never });
    await mountWithApp({ components: { PickPopover }, template: `<PickPopover citekey="${OVERVIEW}" :index="1" text="${TEXT}" />` });
    (document.querySelector('[aria-haspopup="dialog"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(popover()?.querySelector('[role="alert"]')?.textContent).toContain("The drafts could not be listed"));
  });
});

describe("Pick ▾ when the server says no", () => {
  it("says why the sections would not load, and why a dossier was not made", async () => {
    server({ targets: (draft) => (draft ? Promise.reject(new TypeError("network")) : { targets: null, expect: null, undossiered: [] }) as never });
    await opened(`/draft/${NOTES}`);
    buttonIn("Next").click();
    await vi.waitFor(() => expect(popover().querySelector('[role="alert"]')?.textContent).toContain("could not send that"));
    unmountAll();
    const fetcher = server({ targets: (draft) => targets(draft!, { dossier: false }) });
    fetcher.mockImplementation(((path: string) => {
      if (path === "/api/confirm") return answer({ title: "Create?", text: "It creates it.", details: [], choices: null, expect: "c".repeat(64), snapshot: false });
      if (path === "/api/draft/dossier/init") return answer({ refusal: { reason: "refused", message: "No such draft.", exit_code: 1 } }, 422);
      if (path === "/api/draft/dossier/list") return answer(dossierList([]));
      return answer(targets(NOTES, { dossier: false }));
    }) as never);
    await opened(`/draft/${NOTES}`);
    await toSections();
    buttonIn("Create dossier").click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] select")).not.toBeNull());
    const select = document.querySelector("[data-confirm-write] select") as HTMLSelectElement;
    select.value = "survey";
    select.dispatchEvent(new Event("change"));
    await vi.waitFor(() => expect((document.querySelector("[data-confirm-go]") as HTMLButtonElement).disabled).toBe(false), { timeout: 2000 });
    (document.querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(popover().textContent).toContain("No such draft."));
    buttonIn("Create dossier").click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-cancel]")).not.toBeNull());
    (document.querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    buttonIn("Cancel").click();
    await settle();
    expect(popover()).toBeNull();
  });
});
