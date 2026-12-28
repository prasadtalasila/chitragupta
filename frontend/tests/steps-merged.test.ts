import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { menu, stepButton, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const MERGED_IDS = ["snapshot", "rollback", "reviewer-copy", "restore", "export", "redline", "mark-revision"];

describe("a link to a step that is gone", () => {
  it.each(MERGED_IDS)("opens Versions from an old link to %s, keeping the rest of the address", async (id) => {
    const { router } = await stepsAt(observer, 1440, {}, `?step=${id}&pane=draft&usage=corpus&against=001-sent&version=002`);
    expect(router.currentRoute.value.query).toEqual({ step: "versions", pane: "draft", usage: "corpus" });
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step")).toBe("versions");
    expect(menu().at(-1)).toBe("Backup: Versions");
  });

  it("puts the new address in the old link's place in the history", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=scope");
    await router.push("/drafts/dt-overview/survey?step=rollback");
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/drafts/dt-overview/survey?step=versions");
    router.back();
    await vi.waitFor(() => expect(router.currentRoute.value.query.step).toBe("scope"));
  });

  it("falls back to the draft for a step named like a part of every object", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=constructor");
    expect(router.currentRoute.value.query.step).toBe("constructor");
    expect(stepButton("content").getAttribute("aria-current")).toBe("page");
  });
});

describe("a saved list that names only steps that are gone", () => {
  beforeEach(() => localStorage.setItem(`chitragupta.steps.${DRAFT}`, '["snapshot","rollback"]'));

  it("keeps the Backup icon at 1024px", async () => {
    await stepsAt(observer, 1024);
    expect([...document.querySelectorAll("[data-group-icon]")].map((icon) => icon.getAttribute("data-group-icon"))).toEqual(["draft", "backup"]);
  });

  it("lists Versions at 390px", async () => {
    await stepsAt(observer, 390);
    expect(menu()).toEqual(["Draft: ○Content, pending", "Backup: Versions"]);
  });
});
