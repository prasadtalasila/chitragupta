import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getPoints, keepSkeleton } from "@/api/skeleton";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";

import { unmountAll } from "./helpers";
import { text } from "./landing-dom";
import { DRAFT, points } from "./skeleton-data";
import { at, expand, REQUEST, setUp } from "./skeleton-step-dom";
import { stepButton } from "./steps-dom";

vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn(), keepSkeleton: vi.fn() }));

beforeEach(() => {
  setUp();
  vi.mocked(getPoints).mockReset().mockResolvedValue(points());
  vi.mocked(keepSkeleton).mockReset().mockResolvedValue({ draft: DRAFT, snapshot: "002-skeleton-edited" });
});
afterEach(() => {
  unmountAll();
  buffers.clear();
});

describe("Content while the draft is not written", () => {
  it("never shows the points as prose, even before the steps have loaded", async () => {
    await at({}, "content", { steps: "never", text: { draft: DRAFT, text: "# Twins\n\n**Point:** Secret.\n", expect: "e".repeat(64), stage: "skeleton" } });
    await vi.waitFor(() => expect(document.querySelector("[data-not-written]")).not.toBeNull());
    expect(document.querySelector("[data-document]")).toBeNull();
    expect(text()).not.toContain("Secret.");
  });

  it("counts the points, goes to them, and expands from there", async () => {
    await at({ stage: "skeleton" }, "content");
    await vi.waitFor(() => expect(text()).toContain("This draft is still a skeleton of 3 points."));
    expect(document.querySelector("[data-stage-chip]")!.textContent).toBe("Stage: Skeleton");
    expand().click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toBe(REQUEST));
    document.querySelector<HTMLElement>("[data-go-skeleton]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-skeleton-strip]")).not.toBeNull());
    expect(stepButton("skeleton").getAttribute("aria-current")).toBe("page");
  });

  it("keeps nothing while an editor taken down left unsaved text", async () => {
    buffers.set(bufferKey(DRAFT), { text: "x", expect: "e" });
    await at({ stage: "skeleton" }, "content");
    await vi.waitFor(() => expect(expand()).not.toBeNull());
    expand().click();
    await vi.waitFor(() => expect(document.querySelector("[data-expand-problem]")?.textContent).toBe("Save first: the agent reads the saved file."));
    expect(keepSkeleton).not.toHaveBeenCalled();
  });

  it.each([
    ["skeleton-planned", "The agent writes a skeleton first"],
    ["expanding", "It is being written from the skeleton you approved"],
  ] as const)("says why at %s, and offers no expansion there", async (stage, words) => {
    await at({ stage }, "content");
    await vi.waitFor(() => expect(text()).toContain(words));
    expect(document.querySelector("[data-not-written] [data-expand]")).toBeNull();
  });
});
