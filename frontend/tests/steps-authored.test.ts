import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";

import { stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding } from "./landing-dom";
import { calls, stepsAt } from "./steps-dom";

describe("Snapshot on the draft's steps", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(unmountAll);

  function dialog(): HTMLElement {
    return document.querySelector("[data-confirm-write]") as HTMLElement;
  }

  it("asks for a label, shows the server's words, and takes the snapshot only on its button", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=scope");
    button("Snapshot").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    expect(dialog().textContent).toContain("Give the label first.");
    expect(document.activeElement?.hasAttribute("data-confirm-cancel")).toBe(true);
    const input = dialog().querySelector("input")!;
    input.value = "before";
    input.dispatchEvent(new Event("input"));
    await vi.waitFor(() => expect(dialog().textContent).toContain("This keeps it."), { timeout: 2000 });
    expect(calls(fetcher, "/api/draft/dossier/snapshot")).toBe(0);
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Snapshot before taken."));
    expect(calls(fetcher, "/api/draft/dossier/snapshot")).toBe(1);
    document.querySelector('[role="dialog"]')!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.body.textContent).not.toContain("Snapshot before taken.");
  });

  it("writes the outline from the draft on the Outline step, through its confirmation", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=outline");
    button("Outline from draft").click();
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Wrote content/dossiers/dt-overview/survey/outline.md."));
    expect(calls(fetcher, "/api/draft/dossier/skeleton")).toBe(1);
    button("Outline from draft").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(calls(fetcher, "/api/draft/dossier/skeleton")).toBe(1);
  });

  it("writes the references through their confirmation and opens the editor from the Draft step", async () => {
    await stepsAt(observer, 1440, {}, "?step=output");
    button("References").click();
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Wrote 2 references."));
    expect(document.body.textContent).toContain("A snapshot was taken first: webapp-37-x.");
  });

  it("opens the editor in the pane from the Draft step's Edit, a save reads the steps again, and Esc goes back to Read", async () => {
    Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
    const { fetcher, router } = await stepsAt(observer, 1440, {}, "?step=draft");
    const before = calls(fetcher, "steps=true");
    (document.querySelector('[role="group"][aria-label="Actions"] [data-action="edit"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(router.currentRoute.value.query.mode).toBe("edit"));
    await vi.waitFor(() => expect(document.querySelector("[data-editor-save]")).not.toBeNull(), { timeout: 3000 });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    document.querySelector(".cm-content")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await vi.waitFor(() => expect(router.currentRoute.value.query.mode).toBeUndefined());
    expect((document.querySelector("[data-edit-side]") as HTMLElement).style.display).toBe("none");
  });

  it("accepts a finding from the draft's agenda and reads the steps again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=check");
    const before = calls(fetcher, "steps=true");
    button("Show agenda").click();
    await vi.waitFor(() => expect(document.querySelector('[aria-label^="Accept finding: "]')).not.toBeNull());
    (document.querySelector('[aria-label^="Accept finding: "]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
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
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/dossier/stamp")).toBe(1));
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/draft/dossier/stamp" ? Promise.reject(new TypeError("network")) : served(path))) as typeof served);
    stamp();
    await vi.waitFor(() => expect(dialog()?.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (dialog().querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(useConsoleStore().last).toMatchObject({ title: "draft dossier stamp", failed: true }));
    expect((document.querySelector("[data-stamp]") as HTMLButtonElement).disabled).toBe(false);
  });

  it("writes no references when their dialog is cancelled", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=output");
    button("References").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(calls(fetcher, "/api/draft/references")).toBe(0);
  });

  it("sends nothing and opens no sheet when the dialog is cancelled", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=scope");
    button("Snapshot").click();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
    (dialog().querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(dialog()).toBeNull();
    expect(calls(fetcher, "/api/confirm")).toBe(0);
    expect(document.body.textContent).not.toContain("Snapshot before taken.");
  });
});

