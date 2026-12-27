import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";

import { unmountAll } from "./helpers";
import { DRAFT } from "./skeleton-data";
import { at, setUp } from "./skeleton-step-dom";

beforeEach(setUp);
afterEach(() => {
  unmountAll();
  buffers.clear();
});

const unfold = async () => {
  const more = document.querySelector<HTMLDetailsElement>("[data-skeleton-more]")!;
  more.open = true;
  more.dispatchEvent(new Event("toggle"));
  await vi.waitFor(() => expect(more.querySelector("select")).not.toBeNull());
  return more;
};

describe("the skeleton's stage", () => {
  it("moves the skeleton's stage from Skeleton", async () => {
    await at({ stage: "skeleton" });
    const more = await unfold();
    const stage = more.querySelector("select")!;
    expect([...stage.options].map((option) => option.value)).toEqual(["", "skeleton", "expanding"]);
    stage.value = "expanding";
    stage.dispatchEvent(new Event("change"));
    more.querySelector("form")!.requestSubmit();
    await vi.waitFor(() => expect(useConfirmStore().pending?.route).toBe("/api/draft/dossier/stage"));
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, stage: "expanding" });
    expect(more.querySelector("fieldset")!.disabled).toBe(false);
  });

  it("is in the strip above the points, and takes no row under the editor and its cards", async () => {
    await at({ stage: "skeleton" });
    expect(document.querySelector("[data-skeleton-more]")!.closest("[data-skeleton-strip]")).not.toBeNull();
    expect(document.querySelectorAll("[data-skeleton-more]")).toHaveLength(1);
  });

  it("waits for a save, and says so", async () => {
    buffers.set(bufferKey(DRAFT), { text: "# Mine\n", expect: "e".repeat(64) });
    await at({ stage: "skeleton" });
    const more = await unfold();
    await vi.waitFor(() => expect(more.querySelector("fieldset")!.disabled).toBe(true));
    expect(document.getElementById(more.querySelector("fieldset")!.getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it.each(["draft", "revised"] as const)("has none to move once the stage is %s", async (stage) => {
    await at({ stage });
    expect(document.querySelector("[data-skeleton-more]")).toBeNull();
  });
});
