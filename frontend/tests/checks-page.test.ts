import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as files from "@/outputs/files";
import { useAgentStore } from "@/stores/agent";

import { all, check, checksAt, checksOf, find, finding, KEY, NOT_RUN, open, press, row, shown, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-22T10:00:00Z") });
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const groups = () => all("[data-checks-group]").map((group) => [words(group.querySelector("h2")), ...[...group.querySelectorAll("[data-check]")].map(words)]);
const findings = () => all("[data-finding]").map((found) => [...found.querySelectorAll("td")].map((cell) => [...cell.querySelectorAll("p")].map(words).join(" ") || words(cell)));

describe("the list of checks", () => {
  it("lists the checks by question, with slow, old and not run beside a name", async () => {
    await checksAt(observer);
    expect(groups()).toEqual([
      ["Do the sources hold?", "Provenance not run", "Support slow", "Quotation", "Coverage old"],
      ["Is the wording mine?", "Verbatim slow old"],
      ["Is the argument supported?", "Uncited", "Synthesis"],
      ["Who wrote it?", "Authorship not run"],
    ]);
    expect(words(find('[data-pane="step"] [data-screen-heading]'))).toBe("Checks · Twins at a glance");
  });

  it("adds Digest and Union only when the draft has them", async () => {
    await checksAt(observer, { checks: [...checksOf(), check("digest"), check("union")] });
    expect(groups().at(-1)).toEqual(["This kind of document", "Digest", "Union"]);
  });

  it("opens the first check that has run, and says nothing of the others", async () => {
    const { router } = await checksAt(observer);
    expect([open(), row("support").getAttribute("aria-current"), row("quotation").getAttribute("aria-current")]).toEqual(["support", "true", null]);
    expect(router.currentRoute.value.query.check).toBeUndefined();
    expect(document.body.textContent).not.toContain("The quotation result.");
    expect(words(find("[data-check-detail] h2"))).toBe("Support slow");
  });

  it("opens the first check when none has run, and leaves it open while another is run", async () => {
    const { plan } = await checksAt(observer, { checks: checksOf().map((each) => ({ ...each, ...NOT_RUN })) });
    expect(open()).toBe("provenance");
    expect(words(find("[data-check-said]"))).toBe("Not run yet.");
    plan.checks = checksOf();
    useAgentStore().items.push({ kind: "rollback", id: 1, rollback: { draft: DRAFT, version: "001", saved_as: "002", restored: [] } } as never);
    await shown();
    expect([open(), words(row("quotation"))]).toEqual(["provenance", "Quotation"]);
  });

  it("opens the check the address names, and follows it", async () => {
    const { router } = await checksAt(observer, {}, "&check=uncited");
    expect(open()).toBe("uncited");
    await press(row("synthesis"));
    expect([open(), router.currentRoute.value.query.check]).toEqual(["synthesis", "synthesis"]);
    await router.push({ query: { step: "checks", check: "quotation" } });
    await shown();
    expect(open()).toBe("quotation");
  });

  it("falls back when the address names a check this draft does not have", async () => {
    const { asked } = await checksAt(observer, {}, "&check=digest");
    expect(open()).toBe("support");
    expect(asked("aid=digest")).toEqual([]);
  });

  it("says why the results could not be read, and reads them again", async () => {
    const { plan } = await checksAt(observer, { unread: true });
    expect([open(), words(find("[data-checks] [role=alert]"))]).toEqual([null, "The list could not load (500: boom)."]);
    plan.unread = false;
    await press("[data-checks-again]");
    expect([open(), find("[data-checks] [role=alert]")]).toEqual(["support", null]);
  });
});

describe("the open check", () => {
  it("shows the question, the result, the findings and the age of the open check", async () => {
    await checksAt(observer, { findings: { uncited: [finding("a"), finding("b", { section: null, citekey: KEY, line: 9 })] } }, "&check=uncited");
    expect(words(find("[data-check-detail] h2"))).toBe("Uncited");
    expect(find("[data-check-detail]").textContent).toContain("Which sentences cite nothing? Some need no source, such as your own transitions.");
    expect(words(find("[data-check-said]"))).toBe("The uncited result.");
    expect(all("[data-check-detail] th").map(words)).toEqual(["Section", "Sentence", "Show"]);
    expect(findings()).toEqual([
      ["1. One", "Sentence a Note a", "Show in draft"],
      ["", `Sentence b Note b ${KEY}`, "Show in draft"],
    ]);
    expect(words(find("[data-check-age]"))).toBe("2d ago");
    expect(find("[data-check-old]")).toBeNull();
  });

  it("asks for one check's findings at a time, and shows no other's while it waits", async () => {
    const { asked } = await checksAt(observer, { findings: { uncited: [finding("a")], synthesis: [finding("z", { text: "" })] } }, "&check=uncited");
    expect(asked("/api/review/results?").map((path) => new URLSearchParams(path.split("?")[1]).get("aid"))).toEqual([null, "uncited"]);
    row("synthesis").click();
    await Promise.resolve();
    expect(findings().flat().join()).not.toContain("Sentence z");
    await shown();
    expect(findings()).toEqual([["1. One", "Note z", "Show in draft"]]);
  });

  it("marks a report older than the draft", async () => {
    await checksAt(observer, {}, "&check=coverage");
    expect(words(find("[data-check-old]"))).toBe("older than the draft");
  });

  it("draws no table where nothing was found, and no Section column where no finding has one", async () => {
    await checksAt(observer, { findings: { coverage: [finding("a", { section: null, line: null })] } }, "&check=uncited");
    expect(find("[data-check-detail] table")).toBeNull();
    await press(row("coverage"));
    expect(all("[data-check-detail] th").map(words)).toEqual(["Paper"]);
    expect(findings()).toEqual([["Sentence a Note a"]]);
  });

  it("draws a long list a part at a time", async () => {
    const many = Array.from({ length: 45 }, (_, index) => finding(String(index)));
    await checksAt(observer, { findings: { uncited: many } }, "&check=uncited");
    expect(all("[data-finding]")).toHaveLength(20);
    await press("[data-findings-more]");
    expect(all("[data-finding]")).toHaveLength(40);
    await press("[data-findings-more]");
    expect([all("[data-finding]").length, find("[data-findings-more]")]).toEqual([45, null]);
    expect(find("[data-check-detail]").textContent).not.toContain("45");
  });

  it("shows a finding in the draft", async () => {
    const { router } = await checksAt(observer, { findings: { uncited: [finding("a", { line: 1, citekey: "sample_dt_sync_2023" })] } }, "&check=uncited&mode=edit&key=sample_dt_sync_2023");
    const link = find<HTMLAnchorElement>("[data-finding] a");
    expect(link.getAttribute("aria-label")).toBe("Show in draft, line 1");
    await press(link);
    expect(router.currentRoute.value.query).toEqual({ step: "content", check: "uncited", line: "1" });
    await vi.waitFor(() => expect(find("[data-read] [data-target]")?.dataset.line).toBe("1"));
    router.back();
    await vi.waitFor(() => expect(router.currentRoute.value.query.step).toBe("checks"));
    await shown();
    expect(open()).toBe("uncited");
  });

  it("offers no Show in draft for a finding with no line", async () => {
    await checksAt(observer, { findings: { quotation: [finding("a", { line: null, text: "", note: "could not be checked" }), finding("b")] } }, "&check=quotation");
    expect(all("[data-finding]").map((found) => found.querySelector("a") !== null)).toEqual([false, true]);
  });
});

describe("a finding where there is little room", () => {
  it("has its section above it and its button below it, in one column", async () => {
    await checksAt(observer, { findings: { uncited: [finding("a"), finding("b", { section: null, line: null })] } }, "&check=uncited", 390);
    observer.resize(find("[data-findings]"), 350);
    await shown();
    expect(all("[data-check-detail] th").map(words)).toEqual(["Sentence"]);
    expect(all("[data-finding]").map((found) => [...found.querySelectorAll("td")].map((cell) => [...cell.querySelectorAll("p, a")].map(words)))).toEqual([
      [["1. One", "Sentence a", "Note a", "Show in draft"]],
      [["Sentence b", "Note b"]],
    ]);
  });
});

describe("Download", () => {
  const PATHS = { json: "content/review/s.json", tex: "content/review/s.tex", pdf: "content/review/s.pdf", md: "content/review/s.md" };

  it("downloads only the files that exist, PDF first", async () => {
    const saved = vi.spyOn(files, "save").mockImplementation(() => undefined);
    const checks = checksOf().map((each) => (each.aid === "uncited" ? { ...each, files: PATHS } : each));
    await checksAt(observer, { checks, outputs: { [PATHS.pdf]: "%PDF" } }, "&check=uncited");
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["PDF", "Markdown", "LaTeX", "JSON"]);
    await press('[data-download="pdf"]');
    expect(saved.mock.calls.map(([, name]) => name)).toEqual(["s.pdf"]);
    expect(all("[data-download]")).toEqual([]);
    await press(row("quotation"));
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["Make the PDF", "Markdown", "JSON"]);
  });

  it("offers none for a check never run, and says why a file could not be fetched", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=provenance");
    expect(find("[data-check-download]")).toBeNull();
    await press(row("quotation"));
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path: string) => (path.startsWith("/api/output?") ? Promise.resolve(new Response("{}", { status: 404 })) : answered(path)));
    await press("[data-check-download]");
    await press('[data-download="md"]');
    expect(words(find("[data-check-detail] [role=alert]"))).toBe("The file could not load (404).");
  });
});

describe("the checks on a phone", () => {
  it("is a list, then one check, on a phone", async () => {
    const { router } = await checksAt(observer, {}, "", 390);
    expect([open(), row("quotation").getAttribute("aria-current")]).toEqual([null, null]);
    await press(row("quotation"));
    expect([open(), find("[data-check]")]).toEqual(["quotation", null]);
    expect(document.activeElement).toBe(find("[data-check-detail] h2"));
    router.back();
    await vi.waitFor(() => expect(router.currentRoute.value.query.check).toBeUndefined());
    await shown();
    expect(open()).toBeNull();
    expect(document.activeElement).toBe(row("quotation"));
  });

  it("goes back to the list by its own button too, leaving one entry behind it", async () => {
    const { router } = await checksAt(observer, {}, "", 390);
    const back = vi.spyOn(router, "back");
    await press(row("uncited"));
    await press("[data-checks-back]");
    await vi.waitFor(() => expect(open()).toBeNull());
    expect(back).toHaveBeenCalledTimes(1);
  });

  it("opens the check a link names, whose way back is the list", async () => {
    const { router } = await checksAt(observer, {}, "&check=uncited", 390);
    expect(open()).toBe("uncited");
    await press("[data-checks-back]");
    expect([open(), router.currentRoute.value.query]).toEqual([null, { step: "checks" }]);
    expect(row("uncited")).not.toBeNull();
  });
});
