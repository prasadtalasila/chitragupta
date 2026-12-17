import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { BOOK, bookServer, type BookPlan, tablePipeline } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function bookAt(query: string, plan: BookPlan = {}) {
  const fetcher = bookServer(plan);
  await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return fetcher;
}

const DRAFTED = { pipeline: tablePipeline(["ch-vocabulary"]) };

function row(id: string): HTMLElement {
  return document.querySelector(`[data-chapter="${id}"]`) as HTMLElement;
}

function dialog(): HTMLElement {
  return document.querySelector("[data-confirm-write]") as HTMLElement;
}

function bodies(fetcher: ReturnType<typeof bookServer>, path: string): unknown[] {
  return (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

describe("the sign-offs", () => {
  it("signs the outline with the card's words and the name asked again when it changes", async () => {
    localStorage.setItem("chitragupta.signoff.by", "Ada");
    const fetcher = await bookAt("?stop=outline");
    button("Sign the outline…").click();
    await vi.waitFor(() => expect(dialog()?.textContent).toContain("This records that YOU approved outline."));
    expect(bodies(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/spec/sign", body: { book: BOOK, by: "Ada" } }]);
    expect((dialog().querySelector("input") as HTMLInputElement).value).toBe("Ada");
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Signed at digest d1."));
    expect(bodies(fetcher, "/api/draft/spec/sign")).toEqual([{ book: BOOK, by: "Ada", expect: "e".repeat(64) }]);
    expectNoNumberedReference();
  });

  it("accepts a chapter's unit with only the sources the person ticked", async () => {
    const fetcher = await bookAt("?stop=chapters", DRAFTED);
    (row("ch-vocabulary").querySelector("[data-primary]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(dialog()?.querySelectorAll('input[type="checkbox"]')).toHaveLength(2));
    const boxes = [...dialog().querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    expect(boxes.some((box) => box.checked)).toBe(false);
    boxes[0]!.click();
    await vi.waitFor(() => expect(bodies(fetcher, "/api/confirm")).toHaveLength(2));
    await vi.waitFor(() => expect((dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).disabled).toBe(false));
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Accepted ch-vocabulary at digest d2."));
    expect(bodies(fetcher, "/api/draft/unit/accept")).toEqual([{ book: BOOK, unit: "ch-vocabulary", sources: ["sample_dt_sync_2023"], expect: "e".repeat(64) }]);
  });

  it("keeps Assemble unavailable, with why", async () => {
    await bookAt("?stop=assemble");
    (document.querySelector('[data-action="assemble"]') as HTMLButtonElement).focus();
    await vi.waitFor(() => expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Not yet available in the webapp"));
  });

  it("accepts a chapter's finding from its agenda and reads the chapter's steps again", async () => {
    const fetcher = await bookAt("?stop=chapters", DRAFTED);
    await settle();
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length;
    button("Agenda all").click();
    await vi.waitFor(() => expect(document.querySelector('[aria-label^="Accept finding: "]')).not.toBeNull());
    (document.querySelector('[aria-label^="Accept finding: "]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect((dialog()?.querySelector("[data-confirm-go]") as HTMLButtonElement)?.disabled).toBe(false));
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length).toBe(before + 1));
  });

  it("sends nothing when either dialog is cancelled", async () => {
    const fetcher = await bookAt("?stop=outline");
    button("Sign the outline…").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(bodies(fetcher, "/api/draft/spec/sign")).toEqual([]);
    unmountAll();
    observer = stubLanding();
    const again = await bookAt("?stop=chapters", DRAFTED);
    (row("ch-vocabulary").querySelector("[data-primary]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(bodies(again, "/api/draft/unit/accept")).toEqual([]);
  });
});
