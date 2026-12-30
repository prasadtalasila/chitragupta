import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import { stepOf } from "@/workspace/catalogue";
import AgendaView from "@/workspace/AgendaView.vue";
import AppShell from "@/shell/AppShell.vue";

import { all, check, checksAt, checksOf, checksServer, find, finding, FILED, open, press, row, shown, words } from "./checks-dom";
import { answer, FACTORY, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { stepsAt } from "./steps-dom";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const FOLDER = "content/review/dt-overview";
const SUPPORT = `${FOLDER}/survey.support.md`;
const TEXT = ["# Claim support", "", "Two scored.", "", "### Not scored", "", `- \`${FACTORY}\`: no text`, `- \`${SYNC}\`: no text`].join("\n");
const RETENTION = { kind: "retention", modified: FILED, stale: true, files: { md: `${FOLDER}/survey.retention.md`, json: `${FOLDER}/survey.retention.json` } };
const READ = "[data-read-report]";
const CHIP = "[data-only-chip]";
const report = () => find("[data-whole-report]");
const seen = (selector: string) => [...report().querySelectorAll<HTMLElement>(selector)].filter((each) => !each.hidden).map((each) => each.textContent!.trim());

async function linked(hash: string, width = 1440, others = [RETENTION]) {
  const server = checksServer({ others, outputs: { [SUPPORT]: TEXT } });
  const mounted = await mountWithApp(AppShell, {}, hash);
  observer.resize(find("body [data-tier]"), width);
  await shown();
  await shown();
  return { ...mounted, ...server };
}

describe("an address of the retired review page", () => {
  const REVIEWS = "/drafts/dt-overview/survey/-/reviews";

  it("sends an old review page link to Checks on that report", async () => {
    const { router } = await linked(`${REVIEWS}/coverage?as=json&pane=report`);
    const { path, query } = router.currentRoute.value;
    expect([path, query, open()]).toEqual(["/drafts/dt-overview/survey", { step: "checks", check: "coverage" }, "coverage"]);
  });

  it("sends an agenda link to Report", async () => {
    const { router } = await linked(`${REVIEWS}/agenda?usage=x`);
    expect(router.currentRoute.value.query).toEqual({ step: "report", usage: "x" });
    expect(find('[data-step="report"]')).not.toBeNull();
  });

  it("opens Checks with no report named, and the list for one this draft does not have", async () => {
    const { router } = await linked(REVIEWS);
    expect([router.currentRoute.value.query, open()]).toEqual([{ step: "checks" }, "support"]);
    await router.push(`${REVIEWS}/union`);
    await shown();
    expect([open(), find("[data-checks] [role=alert]")]).toEqual(["support", null]);
  });

  it("leaves the browser's Back at the page before it", async () => {
    const { router } = await linked("/drafts/dt-overview/survey?step=content");
    await router.push(`${REVIEWS}/uncited`);
    await shown();
    expect(open()).toBe("uncited");
    router.back();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "content" }));
  });
});

describe("a report no check of the draft makes", () => {
  it("is listed apart, and read whole", async () => {
    const { asked } = await checksAt(observer, { others: [RETENTION], outputs: { [RETENTION.files.md]: "# Retention\n\nKept 80%.\n" } });
    expect(words(find("[data-checks-others]"))).toBe("Other reportsRetention old");
    await press(row("retention"));
    expect([open(), row("retention").getAttribute("aria-current"), row("support").getAttribute("aria-current")]).toEqual(["retention", "true", null]);
    await vi.waitFor(() => expect(seen("p")).toEqual(["Kept 80%."]));
    expect([words(find("[data-check-old]")), find("[data-check-run]"), find("[data-check-age]") !== null]).toEqual(["older than the draft", null, true]);
    expect(asked("aid=retention")).toEqual([]);
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["Markdown", "JSON"]);
  });

  it("offers one filed as JSON only as a download, and says why one failed", async () => {
    const { fetcher } = await checksAt(observer, { others: [{ ...RETENTION, stale: false, files: { json: "content/x.json" } }] }, "&check=retention");
    expect([report(), find("[data-check-old]"), words(row("retention"))]).toEqual([null, null, "Retention"]);
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path: string) => (path.startsWith("/api/output?") ? answer({ detail: "gone" }, 404) : answered(path)));
    await press("[data-check-download]");
    await press("[data-download=json]");
    await vi.waitFor(() => expect(words(find("[data-check-detail] [role=alert]"))).toContain("gone"));
  });

  it("is one page of its own on a phone, narrowed to a paper too", async () => {
    const { router } = await checksAt(observer, { others: [RETENTION], outputs: { [RETENTION.files.md]: TEXT } }, `&check=retention&key=${SYNC}`, 375);
    expect([open(), find("[data-checks-all]")]).toEqual(["retention", null]);
    await vi.waitFor(() => expect(seen("li")).toEqual([`${SYNC}: no text`]));
    await press("[data-checks-back]");
    expect([open(), document.activeElement]).toEqual([null, row("retention")]);
    await press(row("retention"));
    expect(router.currentRoute.value.query).toEqual({ step: "checks", check: "retention" });
  });
});

describe("Read the report", () => {
  it("shows the whole filed report in place, and again after a run", async () => {
    const { plan } = await checksAt(observer, { outputs: { [SUPPORT]: TEXT } }, "&check=support");
    expect([words(find(READ)), find(READ).getAttribute("aria-expanded"), report()]).toEqual(["Read the report", "false", null]);
    await press(READ);
    await vi.waitFor(() => expect(seen("li")).toHaveLength(2));
    expect([words(find(READ)), find(READ).getAttribute("aria-expanded"), report().getAttribute("aria-label")]).toEqual(["Close the report", "true", "The whole Support report"]);
    plan.outputs[SUPPORT] = "# Claim support\n\nNow three.\n";
    plan.filed = "2026-12-21T10:00:00+00:00";
    await press("[data-check-run]");
    await vi.waitFor(() => expect(seen("p")).toEqual(["Now three."]));
    await press(READ);
    expect(report()).toBeNull();
  });

  it("is not offered where there is no text to read", async () => {
    await checksAt(observer, { checks: [...checksOf().slice(0, 1), check("support", { files: { json: "x.json" } })] }, "&check=support");
    expect([find(READ), find("[data-check-download]") !== null]).toEqual([null, true]);
  });

  it("says why it could not be read, and drops an answer that a newer one overtook", async () => {
    const { fetcher, plan } = await checksAt(observer, { outputs: { [SUPPORT]: "# Old\n" } }, "&check=support");
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<Response>;
    const waiting: ((response: Promise<Response>) => void)[] = [];
    fetcher.mockImplementation((path: string, init?: RequestInit) => (path.startsWith("/api/output?") ? new Promise<Response>((done) => waiting.push(done)) : answered(path, init)));
    await press(READ);
    expect(words(report().querySelector("[role=status]"))).toBe("Loading the report…");
    for (const day of ["21", "22"]) {
      plan.filed = `2026-12-${day}T10:00:00+00:00`;
      await press("[data-check-run]");
      await vi.waitFor(() => expect(words(find("[data-check-run]"))).toBe("Run again"));
    }
    waiting[2]!(answered(`/api/output?path=${encodeURIComponent(SUPPORT)}`));
    await vi.waitFor(() => expect(seen("h1")).toEqual(["Old"]));
    waiting[0]!(Promise.resolve(new Response("# Older\n")));
    waiting[1]!(Promise.reject(new TypeError("network")));
    await shown();
    expect(seen("h1")).toEqual(["Old"]);
    plan.filed = "2026-12-23T10:00:00+00:00";
    await press("[data-check-run]");
    await vi.waitFor(() => expect(waiting).toHaveLength(4));
    waiting[3]!(Promise.reject(new TypeError("network")));
    await vi.waitFor(() => expect(words(report())).toBe("The server is not answering."));
  });
});

describe("a check a link narrows to one paper", () => {
  const FOUND = { support: [finding("a", { citekey: SYNC, text: "A claim." }), finding("b", { citekey: FACTORY }), finding("c", { note: `rests on ${SYNC}, twice` })] };

  it("still narrows a report to one paper when a Usage link names it", async () => {
    const { router } = await checksAt(observer, { findings: FOUND, outputs: { [SUPPORT]: TEXT } }, `&check=support&key=${SYNC}&usage=x`);
    expect(all("[data-finding]").map(words)).toEqual([expect.stringContaining("A claim."), expect.stringContaining("twice")]);
    await press(READ);
    await vi.waitFor(() => expect(seen("li")).toEqual([`${SYNC}: no text`]));
    expect(seen("p")).toEqual([]);
    expect([find(CHIP).getAttribute("aria-label"), words(find(CHIP)), find("[data-none-named]")]).toEqual([`Paper: ${SYNC}, remove this filter`, `Paper: ${SYNC} ✕`, null]);
    await press(CHIP);
    expect(router.currentRoute.value.query).toEqual({ step: "checks", check: "support", usage: "x" });
    expect([find(CHIP), all("[data-finding]").length, seen("li").length]).toEqual([null, 3, 2]);
  });

  it("says when nothing names the paper, and goes back to every finding on another check", async () => {
    const { router } = await checksAt(observer, { findings: { uncited: [finding("a")] }, outputs: { [`${FOLDER}/survey.uncited.md`]: "# Uncited\n\nNone.\n" } }, `&check=uncited&key=${SYNC}`);
    expect([words(find("[data-none-named]")), find("[data-findings]")]).toEqual([`No finding here names ${SYNC}`, null]);
    await press(READ);
    await vi.waitFor(() => expect(words(find("[data-only-none]"))).toBe(`No entry in this report names ${SYNC}`));
    expect(find("[data-whole-report] [data-read]").parentElement!.style.display).toBe("none");
    await press(row("synthesis"));
    expect([router.currentRoute.value.query, find(CHIP)]).toEqual([{ step: "checks", check: "synthesis" }, null]);
  });

  it("keeps the text under a heading that names the paper, where a report names it there alone", async () => {
    const text = `# Provenance\n\n## Summary\n\nHow to read this.\n\n## Weak\n\n#### 1. ${FACTORY}\n\nAnother.\n\n## Strong\n\n#### Line 3 \\[@${SYNC}\\]\n\nBest match on page 1.\n\n#### Line 4 \\[@${FACTORY}\\]\n\nBest match on page 2.\n`;
    await checksAt(observer, { outputs: { [SUPPORT]: text } }, `&check=support&key=${SYNC}`);
    await press(READ);
    await vi.waitFor(() => expect(seen("p")).toEqual(["Best match on page 1."]));
    expect(seen("h1, h2, h4")).toEqual(["Provenance", "Strong", `Line 3 [@${SYNC}]`]);
    await press(CHIP);
    expect(seen("h1, h2, h4")).toHaveLength(7);
    expect(find("[data-only-none]")).toBeNull();
  });

  it("does not narrow the check opened in place of one this draft does not have", async () => {
    await checksAt(observer, { findings: FOUND }, `&check=union&key=${SYNC}`);
    expect([open(), find(CHIP), all("[data-finding]").length]).toEqual(["support", null, 3]);
  });

  it("says nothing of findings while there is no report", async () => {
    await checksAt(observer, {}, `&check=provenance&key=${SYNC}`);
    expect([find(CHIP) !== null, find("[data-none-named]")]).toEqual([true, null]);
  });
});

describe("the agenda in the Report step", () => {
  const AGENDA = `${FOLDER}/survey.agenda.md`;

  async function reported(files: () => Promise<unknown>, query = "") {
    const { fetcher } = checksServer({ outputs: { [AGENDA]: TEXT } });
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path: string) => (path.startsWith("/api/review/files?") ? (files() as ReturnType<typeof answered>) : answered(path)));
    const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey?step=report${query}`);
    observer.resize(find("body [data-tier]"), 1440);
    await shown();
    await shown();
    return mounted;
  }
  const listed = (md: string | null) => () => answer({ draft: DRAFT, folder: FOLDER, reports: [{ kind: "agenda", md, json: `${FOLDER}/survey.agenda.json`, modified: FILED, read: null, answers: null, stale: false }] });

  it("reads the filed agenda whole, narrowed to the paper a link names", async () => {
    await reported(listed(AGENDA), `&key=${SYNC}`);
    await press(READ);
    await vi.waitFor(() => expect(seen("li")).toEqual([`${SYNC}: no text`]));
    await press(CHIP);
    expect([find(CHIP), seen("li").length]).toEqual([null, 2]);
    await press(READ);
    expect(report()).toBeNull();
  });

  it.each([["has no text", listed(null)], ["is not listed", () => answer({ draft: DRAFT, folder: FOLDER, reports: [] })]])("offers nothing to read when it %s", async (_, files) => {
    await reported(files);
    expect([find('[aria-label="Filed agenda"]') !== null, find(READ)]).toEqual([true, null]);
  });

  it("says why the agenda's text could not be found", async () => {
    await reported(() => Promise.reject(new TypeError("network")));
    expect([words(find('[aria-label="Filed agenda"] [role=alert]')), find(READ)]).toEqual(["The server is not answering.", null]);
  });

  async function drafts() {
    const asked: Record<string, ((value: unknown) => void)[]> = {};
    const answers = new Proxy({} as Record<string, (value: unknown) => void>, { get: (_, name: string) => (value: unknown) => asked[name]!.forEach((done) => done(value)) });
    const { stepsEntry } = await import("./steps-data");
    vi.stubGlobal("fetch", vi.fn((path: string) => (path.startsWith("/api/review/files?") ? new Promise((done) => (asked[new URLSearchParams(path.split("?")[1]).get("draft")!] ??= []).push(done)) : new Promise(() => undefined))));
    const props = reactive({ step: stepOf("report")!, draft: "a.md", entry: stepsEntry() });
    await mountWithApp({ render: () => h(AgendaView, props) });
    const move = async (draft: string) => {
      props.draft = draft;
      await settle();
    };
    const files = async (name: string) => {
      answers[`${name}.md`]!(answer({ draft: `${name}.md`, folder: FOLDER, reports: [{ kind: "agenda", md: `${FOLDER}/${name}.agenda.md`, json: null, modified: FILED, read: null, answers: null, stale: false }] }));
      await settle();
    };
    return { answers, move, files };
  }

  it("drops a late answer about another draft, and shows none of its text", async () => {
    const { move, files } = await drafts();
    await move("b.md");
    await files("a");
    expect(find(READ)).toBeNull();
    await files("b");
    await press(READ);
    expect(vi.mocked(fetch).mock.calls.map(([path]) => String(path)).filter((path) => path.startsWith("/api/output?"))).toEqual([expect.stringContaining("b.agenda.md")]);
    await move("c.md");
    expect(find(READ)).toBeNull();
    await files("c");
    expect([words(find(READ)), report()]).toEqual(["Read the report", null]);
  });

  it("says nothing of a late failure about another draft", async () => {
    const { answers, move } = await drafts();
    await move("b.md");
    answers["a.md"]!(Promise.reject(new TypeError("network")));
    await settle();
    expect(find("[role=alert]")).toBeNull();
  });

  it("offers nothing to read before one is filed", async () => {
    const { stepsAnswer, stepsEntry } = await import("./steps-data");
    await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ agenda: null })) }, "?step=report");
    expect(find(READ)).toBeNull();
  });
});

