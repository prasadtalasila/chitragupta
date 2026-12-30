import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as reviewFiles from "@/api/reviewFiles";
import PlaceSwitcher from "@/shell/PlaceSwitcher.vue";
import { placeOf } from "@/shell/places";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";

import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import { hrefOf, texts } from "./usage-data";

const count = (draft: string, reports: number, stale: number) => ({ draft, reports, stale, filed_kinds: [], stale_kinds: [] });
const INDEX = { drafts: [count("a.md", 4, 1), count("b.md", 2, 0), count("c.md", 9, 3)] };

function serveIndex(answer: unknown = INDEX) {
  return vi.spyOn(reviewFiles, "getReviewIndex").mockImplementation(() => (answer instanceof Error ? Promise.reject(answer) : Promise.resolve(answer as typeof INDEX)));
}

async function switcherAt(at: string, width = 1440) {
  const mounted = await mountWithApp(PlaceSwitcher, {}, at);
  useLayoutStore().setWidth(width);
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return mounted;
}

beforeEach(() => localStorage.clear());

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

describe("the places", () => {
  it("puts drafts and books under Home and papers under Corpus", () => {
    expect((["landing", "draft", "book", "dossier", "corpus", "reader", "profiles", "activity"] as const).map(placeOf)).toEqual([
      "home",
      "home",
      "home",
      "home",
      "corpus",
      "corpus",
      "profiles",
      "activity",
    ]);
    expect(placeOf(undefined)).toBe("home");
  });
});

describe("the place switcher", () => {
  it("is four segments at 1440px, the current one marked, Activity carrying the stale count", async () => {
    const read = serveIndex();
    await switcherAt("/corpus/search");
    const links = [...document.querySelectorAll<HTMLAnchorElement>("[data-places] a")];
    expect(links.map(hrefOf)).toEqual(["/", "/corpus/ledger", "/profiles/readers/cards", "/activity"]);
    expect(texts("[data-places] a")).toEqual(["Home", "Corpus", "Profiles", "Activity 2, 2 drafts with stale reviews"]);
    expect(document.querySelector('[aria-current="page"]')?.getAttribute("data-place")).toBe("corpus");
    expect(document.querySelector("[data-place-badge]")?.getAttribute("aria-hidden")).toBe("true");
    expect(read).toHaveBeenCalledTimes(1);
  });

  it("reads the index again on each move to another screen, and once for two asks at a time", async () => {
    const read = serveIndex();
    const { router } = await switcherAt("/corpus/search");
    await router.push("/activity");
    await settle();
    expect(read).toHaveBeenCalledTimes(2);
    await Promise.all([useLandingStore().loadReviews(), useLandingStore().loadReviews()]);
    expect(read).toHaveBeenCalledTimes(3);
  });

  it("leaves the read to Home's Continue list on the landing, and shows no badge until it answers", async () => {
    const read = serveIndex();
    await switcherAt("/");
    expect(read).not.toHaveBeenCalled();
    expect(document.querySelector("[data-place-badge]")).toBeNull();
    expect(document.querySelector('[aria-current="page"]')?.getAttribute("data-place")).toBe("home");
  });

  it("shows no badge when no draft has a stale review, or when the index fails", async () => {
    serveIndex({ drafts: [{ draft: "b.md", reports: 2, stale: 0 }] });
    await switcherAt("/activity");
    expect(document.querySelector("[data-place-badge]")).toBeNull();
    expect(document.querySelector('[aria-current="page"]')?.getAttribute("data-place")).toBe("activity");
    unmountAll();
    vi.restoreAllMocks();
    serveIndex(new Error("down"));
    await switcherAt("/corpus/search");
    expect(useLandingStore().reviews).toBeNull();
    expect(document.querySelector("[data-place-badge]")).toBeNull();
  });

  it.each([1024, 375])("is a dropdown on the place's name at %ipx, which closes on choosing", async (width) => {
    serveIndex();
    const { router } = await switcherAt("/corpus/search", width);
    const trigger = document.querySelector<HTMLButtonElement>("[data-place-trigger]")!;
    expect(trigger.getAttribute("data-place")).toBe("corpus");
    expect(trigger.textContent?.replace(/\s+/g, " ").trim()).toBe("Corpus, choose a place2, 2 drafts with stale reviews");
    trigger.click();
    await settle();
    expect(texts('[role="dialog"] nav a')).toEqual(["Home", "Corpus", "Profiles", "Activity 2"]);
    document.querySelector<HTMLAnchorElement>('[role="dialog"] [data-place="activity"]')!.click();
    await settle();
    await settle();
    expect(router.currentRoute.value.path).toBe("/activity");
    expect(document.querySelector('[role="dialog"] nav')).toBeNull();
  });
});
