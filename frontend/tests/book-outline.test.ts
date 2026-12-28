import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useConsoleStore } from "@/stores/console";

import { BOOK, bookServer, type BookPlan, nextOf, pipeline, SIGNED_TEXT, SPEC_TEXT, withNext } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, tab, text } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function outline(plan: BookPlan = {}, width = 1440, query = "?stop=outline") {
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

function paper(): HTMLElement {
  return document.querySelector("[data-paper]") as HTMLElement;
}

function line(): HTMLElement {
  return document.querySelector("[data-next]") as HTMLElement;
}

function box(): HTMLTextAreaElement {
  return paper().querySelector("textarea") as HTMLTextAreaElement;
}

function type(value: string): void {
  box().value = value;
  box().dispatchEvent(new Event("input"));
}

function dialog(): HTMLElement {
  return document.querySelector("[data-confirm-write]") as HTMLElement;
}

async function confirmed(): Promise<void> {
  await vi.waitFor(() => expect((dialog()?.querySelector("[data-confirm-go]") as HTMLButtonElement | null)?.disabled).toBe(false));
  (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
}

async function openTab(name: string): Promise<void> {
  tab(name).dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
  tab(name).click();
  await settle();
}

function bodies(fetcher: ReturnType<typeof bookServer>, path: string): Record<string, unknown>[] {
  return (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

describe("the outline stage", () => {
  it("reads spec.md with the outline's tree beside it and the chapters that changed marked", async () => {
    await outline();
    expect(paper().querySelector("pre")?.textContent).toBe(SPEC_TEXT);
    expect([...document.querySelectorAll('nav[aria-label="Outline"] li')].map((found) => found.textContent!.replace(/\s+/g, " ").trim())).toEqual(["What a Twin Is", "Vocabulary", "Staleness changed"]);
    expect(text()).toContain("2 parts · 2 chapters");
    expect(line().textContent).toContain("Next: sign the outline again; Staleness changed.");
    expect(line().querySelector("[data-next-reason]")!.textContent).toBe("No longer in the outline: ch-old");
    for (const old of ["Changed since sign-off:", "Chapters changed:", "Chapters whose part changed:"]) expect(text()).not.toContain(old);
    expect(text()).not.toContain("content/specs");
    expectNoNumberedReference();
  });

  it("says what a failed read of the text was", async () => {
    await outline({ show: 500 });
    expect(text()).toContain("The list could not load (500: boom).");
    expect(document.querySelector("[data-paper]")).toBeNull();
  });

  it("shows a diff since the sign-off, each added and removed line in words as well as colour", async () => {
    await outline();
    await openTab("Diff since sign-off");
    const lines = [...paper().querySelectorAll("pre span")].map((found) => found.textContent);
    expect(lines).toEqual(["--- signed", "+++ now", "@@ -1,3 +1,5 @@", " # Digital Twin Basics", "+### Vocabulary {#ch-vocabulary}", "-## Old {#part-old}"]);
    expect([...paper().querySelectorAll("pre span")].map((found) => found.className.includes("text-green-700") || found.className.includes("text-destructive"))).toEqual([false, false, false, false, true, true]);
  });

  it.each([
    [{ diff: null, signed: null }, "No copy of the signed text was kept. Sign the outline again to keep one."],
    [{ diff: [] }, "No change since the sign-off."],
  ] as const)("says why a diff is empty: %#", async (fields, said) => {
    const { show } = await import("./book-data");
    await outline({ show: show(fields) });
    await openTab("Diff since sign-off");
    expect(paper().textContent).toContain(said);
  });

  it("says nothing was signed when the outline is unsigned", async () => {
    const unsigned = pipeline();
    unsigned.spec!.state = "unsigned";
    unsigned.spec!.recorded = null;
    unsigned.spec!.chapters = null;
    unsigned.spec!.breakdown = { part: 1, chapter: 2 };
    await outline({ pipeline: unsigned });
    expect(text()).toContain("1 part · 2 chapters");
    await openTab("Diff since sign-off");
    expect(paper().textContent).toContain("Nothing has been signed yet, so there is nothing to compare.");
  });

  it("saves an edit only through the confirmation, which says it does not sign, and shows the result in the paper", async () => {
    const { fetcher } = await outline();
    await openTab("Edit");
    expect(button("Save").disabled).toBe(true);
    expect(button("Sign the outline…").disabled).toBe(false);
    type(`${SPEC_TEXT}### Drift {#ch-drift}\n`);
    await settle();
    expect(button("Save").disabled).toBe(false);
    expect(button("Sign the outline…").disabled).toBe(true);
    expect(line().textContent).toContain("Save or discard your edit before signing.");
    button("Save").click();
    await vi.waitFor(() => expect(bodies(fetcher, "/api/confirm")).toHaveLength(1));
    expect(bodies(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/spec/write", body: { book: BOOK, text: `${SPEC_TEXT}### Drift {#ch-drift}\n`, base: "abd123abd123" } }]);
    await confirmed();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")?.textContent).toContain("Saved. The outline is not signed"));
    expect(bodies(fetcher, "/api/draft/spec/write")[0]).toMatchObject({ book: BOOK, base: "abd123abd123" });
    expect(bodies(fetcher, "/api/draft/spec/sign")).toEqual([]);
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length).toBeGreaterThan(1);
    expect(useConsoleStore().entries.some((entry) => entry.failed)).toBe(false);
  });

  it("says an edit that matches the signed text is the signed text", async () => {
    await outline({ write: { payload: { verb: "draft spec write", command: "c", version: "1", notes: [], path: "p", digest: "d", state: "signed" }, snapshot: null, gate: null } });
    await openTab("Edit");
    type(SIGNED_TEXT);
    await settle();
    button("Save").click();
    await confirmed();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")?.textContent).toContain("The text is the one that was signed."));
  });

  it("shows an outline the core refuses under the editor, as its problems and no path, and keeps the edit", async () => {
    await outline({ write: 409 });
    await openTab("Edit");
    type("# Broken\n");
    await settle();
    button("Save").click();
    await confirmed();
    await vi.waitFor(() => expect(paper().querySelector('[role="alert"]')?.textContent).toBe("[spec] a problem"));
    expect(paper().textContent).not.toContain("/abs/spec.md");
    expect(box().value).toBe("# Broken\n");
    expect(button("Save").disabled).toBe(false);
  });

  it("sends nothing when the save is cancelled, and discards an edit on request", async () => {
    const { fetcher } = await outline();
    await openTab("Edit");
    type("# Other\n");
    await settle();
    button("Save").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(bodies(fetcher, "/api/draft/spec/write")).toEqual([]);
    expect(box().value).toBe("# Other\n");
    button("Discard changes").click();
    await settle();
    expect(box().value).toBe(SPEC_TEXT);
    expect(button("Save").disabled).toBe(true);
  });

  it("keeps an unsaved edit when the outline is read again", async () => {
    await outline();
    await openTab("Edit");
    type("# Mine\n");
    await settle();
    expect(box().value).toBe("# Mine\n");
    await openTab("Diff since sign-off");
    expect(paper().textContent).toContain("Save your edit to include it here.");
  });

  it("checks the chapters against the outline and prints the result in the paper", async () => {
    const { fetcher } = await outline();
    button("Align check").click();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")).not.toBeNull());
    expect(document.querySelector("[data-outline-result]")?.textContent).toContain("ch-staleness: Staleness");
    expect(document.querySelector("[data-outline-result]")?.textContent).toContain("renamed: Old -> New");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/spec/align"))).toHaveLength(1);
  });

  it("says why an align check could not run", async () => {
    await outline({ align: 500 });
    button("Align check").click();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")?.textContent).toContain("The list could not load (500: boom)."));
  });

  it("signs from the next line with the dialog, and prints it in the paper", async () => {
    await outline();
    expect(document.querySelectorAll('[data-action="sign-outline"]')).toHaveLength(1);
    line().querySelector<HTMLElement>('[data-action="sign-outline"]')!.click();
    await confirmed();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")?.textContent).toContain("Signed at digest d1."));
  });

  it("leads on to the chapters once signed, and can still be signed again", async () => {
    const signed = withNext(pipeline(), "signoff_1", nextOf("signed", "the outline is signed.", "chapters"));
    signed.stops[1] = { ...signed.stops[1]!, state: "done", detail: "Signed at digest abc." };
    await outline({ pipeline: signed });
    expect(line().querySelector("a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=chapters`);
    expect(text()).toContain("Signed at digest abc.");
    expect(line().querySelector('[data-action="sign-outline"]')).toBeNull();
    button("Sign the outline…").click();
    await confirmed();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-result]")?.textContent).toContain("Signed at digest d1."));
  });

  it("offers neither Align nor Sign for an outline that does not parse, and still lets it be edited", async () => {
    const stops = pipeline().stops.map((found) => (found.id === "spec" ? { ...found, state: "problems" as const, detail: "[spec] a problem\n1 problem(s) in /abs/spec.md." } : found));
    const { show } = await import("./book-data");
    const broken = withNext(withNext(pipeline({ spec: null, units: null, title: null, stops }), "signoff_1", null), "spec", nextOf("fix-outline", "fix the outline.", "outline"));
    await outline({ pipeline: broken, show: show({ problems: ["a problem"], diff: null, signed: null }) });
    expect(button("Align check").disabled).toBe(true);
    expect(document.querySelector('[data-action="sign-outline"]')).toBeNull();
    expect(text()).toContain("[spec] a problem");
    expect(line().textContent).toContain("Next: fix the outline.");
    button("Edit the outline").click();
    await settle();
    expect(box().value).toBe(SPEC_TEXT);
  });

  it("is a bottom sheet at 375px", async () => {
    await outline({}, 375, "?stop=chapters");
    (document.querySelector('nav[aria-label="Book pipeline"] a') as HTMLElement).click();
    await settle();
    expect(document.querySelector('[role="dialog"] [data-outline]')).not.toBeNull();
  });
});
