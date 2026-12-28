import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { calls, stepsAt } from "./steps-dom";

describe("tier-4 writes on the draft's steps", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(unmountAll);

  function dialog(): HTMLElement {
    return document.querySelector("[data-confirm-write]") as HTMLElement;
  }

  async function references(): Promise<void> {
    await vi.waitFor(() => expect(document.querySelector("[data-more]")).not.toBeNull());
    document.querySelector<HTMLElement>("[data-more]")!.click();
    await settle();
    document.querySelector<HTMLElement>('[data-more-item="references"]')!.click();
  }

  async function go(): Promise<void> {
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy(), { timeout: 2000 });
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
  }

  it("writes the outline skeleton and the references through their confirmations", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=outline");
    await vi.waitFor(() => expect(document.querySelector("[data-from-headings]:not([disabled])")).not.toBeNull());
    document.querySelector<HTMLElement>("[data-from-headings]")!.click();
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/dossier/skeleton")).toBe(1));
    unmountAll();
    observer = stubLanding();
    const next = await stepsAt(observer, 1440, {}, "?step=references");
    await references();
    await go();
    await vi.waitFor(() => expect(calls(next.fetcher, "/api/draft/references")).toBe(1));
  });

  it("logs a retrieval search through its confirmation, reads the steps again and says what the log holds", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=retrieval");
    await vi.waitFor(() => expect(document.querySelector("#retrieval-query")).not.toBeNull());
    expect(document.querySelector("[data-retrieval-told]")!.textContent).toBe("Evidence for retrieve.");
    const input = document.querySelector<HTMLInputElement>("#retrieval-query")!;
    input.value = "twin";
    input.dispatchEvent(new Event("input"));
    (document.querySelector("[data-record-search]") as HTMLInputElement).click();
    const before = calls(fetcher, "steps=true");
    document.querySelector("[data-retrieval-form]")!.dispatchEvent(new Event("submit"));
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/retrieve/search/log")).toBe(1));
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
  });

  it("sends nothing when a confirmation is cancelled", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=references");
    await references();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(dialog()).toBeNull();
    expect(calls(fetcher, "/api/draft/references")).toBe(0);
  });

  it("opens the editor in the pane from the toolbar's Edit, a save reads the steps again, and Esc goes back to Read", async () => {
    Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
    const { fetcher, router } = await stepsAt(observer);
    const before = calls(fetcher, "steps=true");
    (document.querySelector('[role="toolbar"] [data-mode="edit"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(router.currentRoute.value.query.mode).toBe("edit"));
    await vi.waitFor(() => expect(document.querySelector("[data-editor-save]")).not.toBeNull(), { timeout: 3000 });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    document.querySelector(".cm-content")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await vi.waitFor(() => expect(router.currentRoute.value.query.mode).toBeUndefined());
    expect((document.querySelector("[data-edit-side]") as HTMLElement).style.display).toBe("none");
  });

  it("stamps from the toolbar only on the dialog's button, reading the steps again, and says a refused confirmation", async () => {
    const { fetcher } = await stepsAt(observer);
    const stamp = () => (document.querySelector("[data-stamp]") as HTMLButtonElement).click();
    stamp();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(calls(fetcher, "/api/draft/dossier/stamp")).toBe(0);
    const before = calls(fetcher, "steps=true");
    stamp();
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/dossier/stamp")).toBe(1));
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/draft/dossier/stamp" ? Promise.reject(new TypeError("network")) : served(path))) as typeof served);
    stamp();
    await go();
    await vi.waitFor(() => expect(useConsoleStore().last).toMatchObject({ title: "draft dossier stamp", failed: true }));
    expect((document.querySelector("[data-stamp]") as HTMLButtonElement).disabled).toBe(false);
  });
  it("says a refused check and a refused stamp on the line under the toolbar", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { gate: 500 });
    const said = () => document.querySelector<HTMLElement>('[data-result-line] [role="status"]')?.textContent;
    await vi.waitFor(() => expect(document.querySelector("[data-read-side] h1")).not.toBeNull());
    (document.querySelector("[data-gate]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(said()).toContain("The list could not load (500: boom)."));
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/draft/dossier/stamp" ? Promise.reject(new TypeError("network")) : served(path))) as typeof served);
    (document.querySelector("[data-stamp]") as HTMLButtonElement).click();
    await go();
    await vi.waitFor(() => expect(said()).toContain("The server is not answering."));
  });
});
