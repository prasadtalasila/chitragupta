import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getReviewIndex } from "@/api/reviewFiles";
import { commandFor } from "@/review/kinds";
import AppShell from "@/shell/AppShell.vue";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";

import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { dossierEntry, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, text } from "./landing-dom";
import { dossierList } from "./runs-data";

const DRAFT = "content/drafts/dt-overview/survey.md";
const KEY = "dt-overview/survey";
const AT = `/drafts/${KEY}/-/reviews`;
const FOLDER = "content/review/dt-overview";
const KINDS = ["agenda", "coverage", "provenance", "support", "synthesis", "uncited", "verbatim", "quotation"];
const TWO_DAYS_AGO = new Date(Date.now() - 2 * 86_400_000 - 60_000).toISOString();

type Plan = { reports?: () => Promise<unknown>; output?: (path: string) => Promise<unknown>; run?: string[] };

function report(kind: string, run: boolean) {
  return run ? { kind, md: `${FOLDER}/survey.${kind}.md`, json: `${FOLDER}/survey.${kind}.json`, modified: TWO_DAYS_AGO, stale: false } : { kind, md: null, json: null, modified: null, stale: false };
}

function serve(plan: Plan = {}) {
  const run = new Set(plan.run ?? KINDS.slice(0, -1));
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/draft/dossier/list")) return answer({ ...dossierList([KEY]), dossiers: [dossierEntry(KEY, { title: "A survey of twins", genre: "survey" }), dossierEntry("dt-overview/other")] });
    if (path.startsWith("/api/review/files?")) return plan.reports ? plan.reports() : answer({ draft: DRAFT, folder: FOLDER, reports: KINDS.map((kind) => report(kind, run.has(kind))) });
    if (path.startsWith("/api/output?")) {
      const wanted = new URL(path, "http://x").searchParams.get("path")!;
      if (plan.output) return plan.output(wanted);
      const body = wanted.endsWith(".json") ? '{"open": 3}' : `# Review of ${wanted.split("/").pop()}\n\nThree open items.\n`;
      return Promise.resolve(new Response(body, { status: 200 }));
    }
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  withToken();
  observer = stubResizeObserver();
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function reviewAt(width = 1440, at = AT, plan: Plan = {}) {
  const fetcher = serve(plan);
  const mounted = await mountWithApp(AppShell, {}, at);
  await useLandingStore().list();
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

function row(kind: string): HTMLElement {
  return document.querySelector<HTMLElement>(`[data-review-kind="${kind}"]`)!;
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === name || found.getAttribute("aria-label") === name);
}

async function choose(kind: string) {
  row(kind).click();
  for (let round = 0; round < 3; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
}

describe("the review page at 1440px", () => {
  it("lists one row per kind with its age or not run, and opens the agenda first", async () => {
    await reviewAt();
    expect([...document.querySelectorAll<HTMLElement>("[data-review-kind]")].map((found) => found.querySelector("[data-part=label]")?.textContent)).toEqual([
      "Agenda", "Coverage", "Provenance", "Support", "Synthesis", "Uncited", "Verbatim", "Quotation",
    ]);
    expect(row("agenda").textContent).toContain("2d ago");
    expect(row("quotation").textContent).toContain("not run");
    expect(row("agenda").getAttribute("aria-current")).toBe("true");
    expect(document.querySelector('[data-pane="report"] h2')?.textContent).toBe("Agenda");
    await vi.waitFor(() => expect(document.querySelector('[data-pane="report"] [data-read]')?.textContent).toContain("Three open items."));
    expect(button("Edit")).toBeUndefined();
  });

  it("shows the JSON copy in a pre from .json, and the Markdown again from .md", async () => {
    const { router } = await reviewAt();
    button(".json")!.click();
    await settle();
    expect(router.currentRoute.value.query.as).toBe("json");
    await vi.waitFor(() => expect(document.querySelector('[data-pane="report"] pre')?.textContent).toBe('{"open": 3}'));
    button(".md")!.click();
    await settle();
    expect(router.currentRoute.value.query.as).toBeUndefined();
  });

  it("says a kind is not run yet and the command that runs it", async () => {
    const { router } = await reviewAt();
    await choose("quotation");
    expect(router.currentRoute.value.path).toBe(`${AT}/quotation`);
    expect(text()).toContain("Not run yet");
    expect(document.querySelector('[data-pane="report"] code')?.textContent).toBe(`python -m chitragupta.review quotation ${DRAFT} --write`);
    expect(button(".json")).toBeUndefined();
  });

  it.each([
    ["agenda", `python -m chitragupta.review agenda ${DRAFT}`],
    ["coverage", `python -m chitragupta.review coverage ${DRAFT} --query "…" --write`],
    ["verbatim", `python -m chitragupta.review verbatim scan ${DRAFT} --write`],
    ["provenance", `python -m chitragupta.review provenance ${DRAFT}`],
    ["support", `python -m chitragupta.review support ${DRAFT} --write`],
  ])("names %s's own command", async (kind, command) => {
    await reviewAt(1440, `${AT}/${kind}`, { run: [] });
    expect(document.querySelector('[data-pane="report"] code')?.textContent).toBe(command);
  });

  it("opens the first kind run when the agenda is not, and the agenda when none is", async () => {
    await reviewAt(1440, AT, { run: ["support"] });
    expect(row("support").getAttribute("aria-current")).toBe("true");
    unmountAll();
    await reviewAt(1440, AT, { run: [] });
    expect(row("agenda").getAttribute("aria-current")).toBe("true");
  });

  it("ends the crumbs in Reviews, the title linking to the draft", async () => {
    await reviewAt();
    const items = [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')];
    expect(items.map((item) => item.textContent?.replace("▸", "").trim())).toEqual(["Survey", "A survey of twins", "Reviews"]);
    expect(items[1]?.querySelector("a")?.getAttribute("href")).toBe(`#/drafts/${KEY}`);
  });

  it("says why the reports would not list, and a report that would not load", async () => {
    await reviewAt(1440, AT, { reports: () => answer({ refusal: { reason: "not_found", message: "No such draft.", exit_code: 1 } }, 404) });
    expect(text()).toContain("No such draft.");
    unmountAll();
    await reviewAt(1440, AT, { reports: () => Promise.reject(new TypeError("network")) });
    expect(text()).toContain("The server is not answering.");
    unmountAll();
    await reviewAt(1440, AT, { output: () => Promise.reject(new TypeError("network")) });
    expect(text()).toContain("The server is not answering.");
  });

  it("names a kind it does not know by its own word, and makes up no command for it", async () => {
    await reviewAt(1440, `${AT}/figure`, { reports: () => answer({ draft: DRAFT, folder: FOLDER, reports: [report("agenda", true), report("figure", false)] }) });
    expect(row("figure").querySelector("[data-part=label]")?.textContent).toBe("Figure");
    expect(text()).toContain("Not run yet");
    expect(document.querySelector('[data-pane="report"] code')).toBeNull();
  });

  it("quotes a draft path the shell would split", () => {
    expect(commandFor("agenda", "content/drafts/my draft's.md")).toBe("python -m chitragupta.review agenda 'content/drafts/my draft'\\''s.md'");
    expect(commandFor("support", "content/drafts/a$b.md")).toBe("python -m chitragupta.review support 'content/drafts/a$b.md' --write");
  });
});

describe("the review page's list and its reads", () => {
  it("reopens a hidden list from its strip at 1440px, and opens the drawer from it at 1024px", async () => {
    await reviewAt();
    expect(document.querySelector('[aria-label="Resize the review list"]')).not.toBeNull();
    button("Hide the review list")!.click();
    await settle();
    button("Show the review list")!.click();
    await settle();
    expect(document.querySelector('[data-pane="files"]')?.closest("[hidden]")).toBeNull();
    unmountAll();
    await reviewAt(1024);
    button("Show the review list")!.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    await choose("coverage");
    expect(useShellStore().corpusDrawerOpen).toBe(false);
  });

  it("drops a report that answers after another was chosen", async () => {
    let release!: () => void;
    const held = new Promise<void>((done) => (release = done));
    await reviewAt(1440, AT, {
      output: async (path) => {
        if (path.includes("agenda")) await held;
        return new Response(`# ${path}\n`, { status: 200 });
      },
    });
    await choose("coverage");
    release();
    await settle();
    await vi.waitFor(() => expect(document.querySelector('[data-pane="report"] [data-read]')?.textContent).toContain("coverage"));
    expect(document.querySelector('[data-pane="report"] [data-read]')?.textContent).not.toContain("agenda");
  });

  it("shows a report filed only as JSON in a pre, and a kind the reports lack as not run", async () => {
    const reports = () => answer({ draft: DRAFT, folder: FOLDER, reports: [report("agenda", true), { ...report("coverage", true), md: null }] });
    const { router } = await reviewAt(1440, `${AT}/coverage`, { reports });
    await vi.waitFor(() => expect(document.querySelector('[data-pane="report"] pre')?.textContent).toBe('{"open": 3}'));
    expect(button(".json")).toBeUndefined();
    await router.replace(`${AT}/bogus`);
    await settle();
    expect(text()).toContain("Not run yet");
  });

  it("drops the last draft's problem on moving to another draft", async () => {
    let calls = 0;
    const reports = () => (calls++ ? answer({ draft: DRAFT, folder: FOLDER, reports: KINDS.map((kind) => report(kind, false)) }) : Promise.reject(new TypeError("network")));
    const { router } = await reviewAt(1440, AT, { reports });
    expect(text()).toContain("The server is not answering.");
    await router.replace("/drafts/dt-overview/other/-/reviews");
    await vi.dynamicImportSettled();
    await settle();
    expect(text()).not.toContain("The server is not answering.");
    expect(text()).toContain("Not run yet");
  });

  it("reads the index of every draft's report count", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ drafts: [{ draft: DRAFT, reports: 7, stale: 1 }] })));
    expect(await getReviewIndex()).toEqual({ drafts: [{ draft: DRAFT, reports: 7, stale: 1 }] });
  });
});

describe("the review page below 900px", () => {
  it("is Reviews · Report · Agent, and choosing a kind opens the Report tab", async () => {
    const { router } = await reviewAt(375);
    expect([...document.querySelectorAll('[aria-label="Screens"] [role="tab"]')].map((tab) => tab.textContent?.trim())).toEqual(["Reviews", "Report", "Agent"]);
    await choose("support");
    expect(router.currentRoute.value.query.pane).toBe("report");
  });
});
