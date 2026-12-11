import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as corpusApi from "@/api/corpus";
import * as draftsApi from "@/api/drafts";
import * as topicsApi from "@/api/topics";
import * as usageApi from "@/api/usage";
import UsageView from "@/usage/UsageView.vue";

import { items, SYNC } from "./corpus-data";
import { dossierEntry, mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import "./usage-data";

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(draftsApi, "listDrafts").mockResolvedValue({ dossiers: [dossierEntry("dt-overview/survey"), dossierEntry("notes")] } as never);
  vi.spyOn(corpusApi, "getLedger").mockResolvedValue(items(null, null));
  vi.spyOn(topicsApi, "getDraftUse").mockResolvedValue([{ topic: "digital twin", members: 3, used: 1, rejected: 0, unused: 2 }]);
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function usageAt(at = "/corpus/usage") {
  const mounted = await mountWithApp(UsageView, {}, at);
  await settle();
  return mounted;
}

function options(field: string): [string | null, string | null][] {
  return [...document.querySelectorAll(`[data-field="${field}"] datalist option`)].map((found) => [found.getAttribute("value"), found.getAttribute("label")]);
}

function press(label: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-segmented] button")].find((found) => found.textContent?.trim() === label) as HTMLButtonElement;
}

function submit(): void {
  document.querySelector<HTMLButtonElement>("button[type=submit]")!.click();
}

describe("the Usage form", () => {
  it("offers dossier names, ledger titles and topic labels as suggestions", async () => {
    await usageAt();
    expect(options("draft")).toEqual([["dt-overview/survey", null], ["notes", null]]);
    expect(options("paper").find(([value]) => value === SYNC)).toEqual([SYNC, "State Synchronisation Strategies for Operational Digital Twins"]);
    expect(options("topic")).toEqual([["digital twin", null]]);
    expect(document.body.textContent).toContain("Every field narrows the answer; a blank field means all.");
    expect(document.body.textContent).toContain("Runs draft dossier discover and shows the answer here");
  });

  it("starts with Any pressed and no grouping pressed", async () => {
    await usageAt();
    expect(press("Any").getAttribute("aria-pressed")).toBe("true");
    expect(["Paper", "Draft", "Topic"].map((name) => press(name).getAttribute("aria-pressed"))).toEqual(["false", "false", "false"]);
  });

  it("asks a blank form as ask=1 and no other key", async () => {
    const { router } = await usageAt();
    submit();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ ask: "1" });
  });

  it("sends the verdict and grouping pressed, and the fields typed", async () => {
    const { router } = await usageAt();
    press("Rejected").click();
    press("Draft").click();
    await settle();
    const type = (name: string, value: string) => {
      const input = document.querySelector<HTMLInputElement>(`[data-field="${name}"] input`)!;
      input.value = value;
      input.dispatchEvent(new Event("input"));
    };
    type("paper", SYNC);
    type("limit", "7");
    submit();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ ask: "1", paper: SYNC, verdict: "rejected", group: "draft", limit: "7" });
  });

  it("lets a pressed grouping be pressed off, and Any clear the verdict", async () => {
    const { router } = await usageAt();
    press("Kept").click();
    press("Any").click();
    press("Paper").click();
    press("Paper").click();
    await settle();
    submit();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ ask: "1" });
  });

  it("comes back filled from the URL, and shows the results shell when asked", async () => {
    await usageAt("/corpus/usage?draft=notes&verdict=cited&group=topic&limit=3");
    expect(document.querySelector<HTMLInputElement>('[data-field="draft"] input')!.value).toBe("notes");
    expect(press("Cited").getAttribute("aria-pressed")).toBe("true");
    expect(press("Topic").getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector<HTMLInputElement>('[data-field="limit"] input')!.value).toBe("3");
    unmountAll();
    vi.spyOn(usageApi, "getAnswer").mockReturnValue(new Promise(() => undefined));
    await usageAt("/corpus/usage?ask=1");
    expect(document.querySelector("[data-usage-results]")).not.toBeNull();
    expect(document.querySelector("[data-usage-form]")).toBeNull();
  });

  it("works without suggestions when the server is not answering", async () => {
    vi.spyOn(draftsApi, "listDrafts").mockRejectedValue(new Error("offline"));
    vi.spyOn(topicsApi, "getDraftUse").mockRejectedValue(new Error("offline"));
    await usageAt();
    expect(options("draft")).toEqual([]);
    expect(options("topic")).toEqual([]);
    expect(document.querySelector('[data-field="paper"] input')).not.toBeNull();
  });
});
