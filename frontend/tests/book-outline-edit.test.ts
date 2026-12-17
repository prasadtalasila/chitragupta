import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useBookStore } from "@/stores/book";

import { BOOK, bookServer, type BookPlan, pipeline, show } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding, tab } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function outline(plan: BookPlan = {}) {
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}?stop=outline`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

function box(): HTMLTextAreaElement {
  return document.querySelector("[data-paper] textarea") as HTMLTextAreaElement;
}

function type(value: string): void {
  box().value = value;
  box().dispatchEvent(new Event("input"));
}

async function openEdit(): Promise<void> {
  tab("Edit").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
  tab("Edit").click();
  await settle();
}

function writes(fetcher: ReturnType<typeof bookServer>): unknown[] {
  return fetcher.mock.calls.filter(([found]) => found === "/api/draft/spec/write");
}

describe("an unsaved edit of the outline", () => {
  it("refuses to save an edit over a spec.md that changed on disk, and offers to reload it", async () => {
    const plan: BookPlan = {};
    const { fetcher } = await outline(plan);
    await openEdit();
    type("# Mine\n");
    await settle();
    plan.show = show({ digest: "disk0disk000", text: "# Changed on disk\n" });
    const moved = pipeline();
    moved.spec!.digest = "disk0disk000";
    plan.pipeline = moved;
    await useBookStore().refresh(BOOK);
    await settle();
    expect(box().value).toBe("# Mine\n");
    expect(document.querySelector("[data-outline-changed]")?.textContent).toContain("changed on disk since you began editing");
    expect(button("Save").disabled).toBe(true);
    expect(writes(fetcher)).toEqual([]);
    button("Reload from disk").click();
    await settle();
    expect(box().value).toBe("# Changed on disk\n");
    expect(document.querySelector("[data-outline-changed]")).toBeNull();
  });

  it("asks before an unsaved edit is lost by leaving the stage, and not when there is none", async () => {
    const { router } = await outline();
    const ask = vi.spyOn(window, "confirm").mockReturnValue(false);
    await openEdit();
    await router.replace({ query: { stop: "chapters" } });
    await settle();
    expect(ask).not.toHaveBeenCalled();
    expect(router.currentRoute.value.query.stop).toBe("chapters");
  });

  it("keeps the stage when the person declines to lose the edit, and leaves when they agree", async () => {
    const { router } = await outline();
    const ask = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    await openEdit();
    type("# Mine\n");
    await settle();
    await router.replace({ query: { stop: "chapters" } });
    expect([ask.mock.calls.length, router.currentRoute.value.query.stop]).toEqual([1, "outline"]);
    await router.replace({ query: { stop: "chapters" } });
    expect([ask.mock.calls.length, router.currentRoute.value.query.stop]).toEqual([2, "chapters"]);
  });

  it("does not ask when a link that names no stage keeps the person on the outline", async () => {
    const { router } = await outline();
    const ask = vi.spyOn(window, "confirm").mockReturnValue(false);
    await openEdit();
    type("# Mine\n");
    await settle();
    await router.replace({ query: {} });
    expect(ask).not.toHaveBeenCalled();
  });

  it("marks an unsaved edit for the browser's own leave prompt", async () => {
    await outline();
    await openEdit();
    const clean = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    type("# Mine\n");
    await settle();
    const dirty = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(dirty);
    expect(dirty.defaultPrevented).toBe(true);
  });
});
