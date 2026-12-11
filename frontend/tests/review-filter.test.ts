import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useLandingStore } from "@/stores/landing";

import { withToken } from "./agent-server";
import { answer, FACTORY, SYNC } from "./corpus-data";
import { dossierEntry, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { dossierList } from "./runs-data";

const DRAFT = "content/drafts/dt-overview/survey.md";
const KEY = "dt-overview/survey";
const AT = `/drafts/${KEY}/-/reviews`;
const FOLDER = "content/review/dt-overview";
const KINDS = ["support", "coverage"];
const SUPPORT = ["# Claim support", "", "## Summary", "", "Two scored.", "", "### Not scored", "", `- \`${FACTORY}\`: no text`, `- \`${SYNC}\`: no text`].join("\n");

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  withToken();
  observer = stubResizeObserver();
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/dossier/list")) return answer({ ...dossierList([KEY]), dossiers: [dossierEntry(KEY, { title: "A survey of twins", genre: "survey" })] });
      if (path.startsWith("/api/review/files?")) {
        return answer({ draft: DRAFT, folder: FOLDER, reports: KINDS.map((kind) => ({ kind, md: `${FOLDER}/survey.${kind}.md`, json: `${FOLDER}/survey.${kind}.json`, modified: "2026-12-01T00:00:00Z", stale: false })) });
      }
      if (path.startsWith("/api/output?")) {
        const wanted = new URL(path, "http://x").searchParams.get("path")!;
        const body = wanted.endsWith(".json") ? "{}" : wanted.includes("support") ? SUPPORT : "# Coverage\n\n- section one\n";
        return Promise.resolve(new Response(body, { status: 200 }));
      }
      return new Promise(() => undefined);
    }),
  );
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function reviewAt(at: string) {
  const mounted = await mountWithApp(AppShell, {}, at);
  await useLandingStore().list();
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  for (let round = 0; round < 4; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return mounted;
}

function chip(): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((found) => found.textContent?.includes(`Paper: ${SYNC}`));
}

function visible(selector: string): string[] {
  return [...document.querySelector("[data-read]")!.querySelectorAll<HTMLElement>(selector)].filter((found) => !found.hidden).map((found) => found.textContent!.trim());
}

describe("the review page at a link from Usage", () => {
  it("keeps only the entries naming the paper, headings kept, until the chip is removed", async () => {
    const { router } = await reviewAt(`${AT}/support?key=${SYNC}&usage=paper%3D${SYNC}%26ask%3D1`);
    await vi.waitFor(() => expect(document.querySelector("[data-read] li")).not.toBeNull());
    expect(visible("li")).toEqual([`${SYNC}: no text`]);
    expect(visible("p")).toEqual([]);
    expect(visible("h1, h2, h3")).toEqual(["Claim support", "Summary", "Not scored"]);
    expect(chip()?.getAttribute("aria-label")).toBe(`Paper: ${SYNC}, remove this filter`);
    expect(chip()?.textContent?.replace(/\s+/g, " ").trim()).toBe(`Paper: ${SYNC} ✕`);
    expect(document.querySelector("[data-only-none]")).toBeNull();
    chip()!.click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ usage: `paper=${SYNC}&ask=1` });
    expect(chip()).toBeUndefined();
    expect(visible("li")).toHaveLength(2);
  });

  it("says when no entry of the report names the paper", async () => {
    await reviewAt(`${AT}/coverage?key=${SYNC}`);
    await vi.waitFor(() => expect(document.querySelector("[data-only-none]")).not.toBeNull());
    expect(document.querySelector("[data-only-none]")!.textContent).toBe(`No entry in this report names ${SYNC}`);
    expect(chip()).toBeDefined();
  });

  it("filters nothing in the JSON view", async () => {
    await reviewAt(`${AT}/support?key=${SYNC}&as=json`);
    await vi.waitFor(() => expect(document.querySelector("pre")).not.toBeNull());
    expect(chip()).toBeUndefined();
  });
});
