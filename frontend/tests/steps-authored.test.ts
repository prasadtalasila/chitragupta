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

  async function submit(): Promise<void> {
    await vi.waitFor(() => expect(document.querySelector("[data-run-form] form button[type=submit]")).not.toBeNull());
    (document.querySelector("[data-run-form] form button[type=submit]") as HTMLButtonElement).click();
  }

  async function go(): Promise<void> {
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy(), { timeout: 2000 });
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
  }

  it("takes a snapshot with its label only on the dialog's button, and logs it", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=snapshot");
    await vi.waitFor(() => expect(document.querySelector("#command-field-label")).not.toBeNull());
    const input = document.querySelector<HTMLInputElement>("#command-field-label")!;
    input.value = "before";
    input.dispatchEvent(new Event("input"));
    await submit();
    await vi.waitFor(() => expect(dialog()?.textContent).toContain("This keeps it."), { timeout: 2000 });
    expect(calls(fetcher, "/api/draft/dossier/snapshot")).toBe(0);
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/dossier/snapshot")).toBe(1));
    await vi.waitFor(() => expect(useConsoleStore().last?.text).toContain("Snapshot: 005-before"));
  });

  it("writes the outline skeleton and the references through their confirmations", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=outline");
    await vi.waitFor(() => expect(document.querySelector("[data-from-headings]:not([disabled])")).not.toBeNull());
    document.querySelector<HTMLElement>("[data-from-headings]")!.click();
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/dossier/skeleton")).toBe(1));
    unmountAll();
    observer = stubLanding();
    const next = await stepsAt(observer, 1440, {}, "?step=references");
    await submit();
    await go();
    await vi.waitFor(() => expect(calls(next.fetcher, "/api/draft/references")).toBe(1));
  });

  it("logs a retrieval search through its confirmation and reads the steps again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=retrieval");
    (document.querySelector('[data-retrieval-logs] [data-run="POST /api/draft/retrieve/search/log"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("#command-field-query")).not.toBeNull());
    const input = document.querySelector<HTMLInputElement>("#command-field-query")!;
    input.value = "twin";
    input.dispatchEvent(new Event("input"));
    const before = calls(fetcher, "steps=true");
    await submit();
    await go();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/retrieve/search/log")).toBe(1));
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
  });

  it("sends nothing when a confirmation is cancelled", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=references");
    await submit();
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
  it("says a refused Gate or Stamp beside the toolbar on the narrow tier, where the console is folded", async () => {
    const { fetcher } = await stepsAt(observer, 375, { gate: 500 }, "?pane=draft");
    const said = () => document.querySelector<HTMLElement>("[data-toolbar-refused]");
    expect(said()?.textContent ?? "").toBe("");
    expect(said()?.getAttribute("aria-live")).toBe("polite");
    (document.querySelector("[data-gate]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(said()?.textContent).toBe("Gate refused: The list could not load (500: boom)."));
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/draft/dossier/stamp" ? Promise.reject(new TypeError("network")) : served(path))) as typeof served);
    (document.querySelector("[data-more]") as HTMLButtonElement).click();
    await settle();
    (document.querySelector('[data-more-item="stamp"]') as HTMLButtonElement).click();
    await settle();
    await vi.waitFor(() => expect(said()?.textContent).toBe(""));
    await go();
    await vi.waitFor(() => expect(said()?.textContent).toBe("Stamp refused: The server is not answering."));
  });
});
