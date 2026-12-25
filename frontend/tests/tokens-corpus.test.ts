import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { BY_DRAFT, BY_SKILL, SESSIONS, tokensAnswer, tokensAsked, tokensRow, tokensServer } from "./tokens-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
});

afterEach(unmountAll);

async function tokensAt(at = "/corpus/tokens") {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return mounted;
}

function rows(): string[][] {
  return [...document.querySelectorAll("[data-tokens-row]")].map((row) => [...row.querySelectorAll("th, td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
}

function pill(label: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-tokens-by] button")].find((found) => found.textContent?.trim() === label)!;
}

function chooser(): HTMLSelectElement {
  return document.querySelector<HTMLSelectElement>("[data-tokens-draft]")!;
}

const QUERY = (by: string, draft = "") => `/api/draft/tokens/show?${new URLSearchParams(draft ? { draft, by } : { by })}`;

describe("the corpus's Project › Tokens", () => {
  it("shows Tokens in the Project group with the corpus total", async () => {
    tokensServer({ draft: BY_DRAFT });
    await tokensAt("/corpus/ledger");
    const groups = [...document.querySelectorAll("[data-corpus-menu] section")].map((section) => [
      section.querySelector("h3")?.textContent,
      [...section.querySelectorAll("a")].map((link) => link.textContent!.replace(/\s+/g, " ").trim()),
    ]);
    expect(groups.map(([label]) => label)).toEqual(["Papers", "Topics", "Citations", "Maintain", "Project"]);
    expect(groups[4]![1]).toEqual(["Tokens, ≥ 9.40M", "Doctor"]);
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Papers▸Ledger");
  });

  it("groups by draft, with the unattributed row, the All row, bars and the log's line count", async () => {
    const fetcher = tokensServer({ draft: BY_DRAFT });
    await tokensAt();
    expect(tokensAsked(fetcher)).toEqual([QUERY("draft"), QUERY("draft")]);
    expect(document.querySelector('[data-pane="view"] h2')?.textContent).toBe("Tokens");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Project▸Tokens");
    expect(pill("Draft").getAttribute("aria-pressed")).toBe("true");
    expect([...document.querySelectorAll("[data-tokens-table] thead th")].map((found) => found.textContent!.trim())).toEqual(["Draft", "Sessions", "Input", "Output", "Total", ""]);
    expect(rows()).toEqual([
      ["dt-overview/survey.md", "2", "4.50M", "34.0k", "4.53M", ""],
      ["dt-overview/other.md", "3", "3.59M", "52.0k", "≥ 3.64M", ""],
      ["unattributed (not tied to a draft)", "2", "1.21M", "9.00k", "1.22M", ""],
      ["All", "7", "9.30M", "95.0k", "≥ 9.40M", ""],
    ]);
    expect([...document.querySelectorAll<HTMLElement>("[data-tokens-bar]")].map((found) => found.style.width)).toEqual(["48.3%", "38.8%", "13%"]);
    expect(document.querySelector("[data-tokens-lines]")?.textContent?.trim()).toBe("content/tokens.jsonl · 41 lines");
    expect(document.body.textContent).not.toMatch(/\$|USD|31\.25|0\.42/);
    expect(document.querySelector("[data-tokens-earlier]")).toBeNull();
    expect(document.querySelector("[data-tokens-subagents]")).toBeNull();
  });

  it("marks a figure from a Codex session and says its subagent threads may be missing", async () => {
    const codex = { ...BY_DRAFT.rows[0]!, subagents_unknown: true };
    tokensServer({ draft: tokensAnswer({ ...BY_DRAFT, rows: [codex], summary: { ...BY_DRAFT.summary, subagents_unknown: true } }) });
    await tokensAt();
    expect(rows()[0]).toEqual(["dt-overview/survey.md", "2", "4.50M", "34.0k", "4.53M †", ""]);
    expect(document.querySelector("[data-tokens-subagents]")?.textContent).toBe("† marked from a Codex session: what the subagent threads it launched spent may not be included.");
  });

  it("stars a figure that includes earlier session work and says why", async () => {
    const earlier = { ...BY_DRAFT.rows[0]!, includes_earlier: true };
    tokensServer({ draft: tokensAnswer({ ...BY_DRAFT, rows: [earlier], summary: { ...BY_DRAFT.summary, includes_earlier: true } }) });
    await tokensAt();
    expect(rows()[0]).toEqual(["dt-overview/survey.md", "2", "4.50M", "34.0k", "4.53M *", ""]);
    expect(document.querySelector("[data-tokens-earlier]")?.textContent).toBe("* includes what the same session did before the run started: no start line bounds it.");
  });

  it("links a draft row to the dossier whose draft is exactly that path, and nothing else", async () => {
    tokensServer({ draft: BY_DRAFT });
    await tokensAt();
    expect([...document.querySelectorAll("[data-tokens-row] a")].map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["dt-overview/survey.md", "#/drafts/dt-overview/survey?step=tokens"],
    ]);
    expect(rows()[1]![0]).toBe("dt-overview/other.md");
  });

  it("asks again with each pill's grouping and keeps it in the address", async () => {
    const fetcher = tokensServer({ draft: BY_DRAFT, skill: BY_SKILL, session: SESSIONS });
    const { router } = await tokensAt();
    pill("Skill").click();
    await settle();
    expect(router.currentRoute.value.query.by).toBe("skill");
    expect(pill("Skill").getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector("[data-tokens-table] thead th")?.textContent?.trim()).toBe("Skill");
    expect(rows()[0]).toEqual(["draft-reviser", "4", "5.00M", "40.0k", "5.04M", ""]);
    pill("Harness").click();
    await settle();
    pill("Session").click();
    await settle();
    expect(document.querySelector("[data-tokens-table] thead th")?.textContent?.trim()).toBe("Session");
    expect(tokensAsked(fetcher)).toEqual([QUERY("draft"), QUERY("draft"), QUERY("skill"), QUERY("harness"), QUERY("session")]);
  });

  it("fills the draft chooser from the by-draft rows and narrows to the one chosen", async () => {
    const fetcher = tokensServer({ draft: BY_DRAFT, "draft|dt-overview/other.md": tokensAnswer({ rows: [BY_DRAFT.rows[1]!], summary: BY_DRAFT.rows[1]!, lines: 41 }) });
    const { router } = await tokensAt("/corpus/tokens?by=skill");
    expect([...chooser().options].map((found) => [found.value, found.textContent])).toEqual([
      ["", "All drafts"],
      ["dt-overview/survey.md", "dt-overview/survey.md"],
      ["dt-overview/other.md", "dt-overview/other.md"],
    ]);
    chooser().value = "dt-overview/other.md";
    chooser().dispatchEvent(new Event("change"));
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ by: "skill", draft: "dt-overview/other.md" });
    pill("Draft").click();
    await settle();
    expect(rows()).toEqual([
      ["dt-overview/other.md", "3", "3.59M", "52.0k", "≥ 3.64M", ""],
      ["All", "3", "3.59M", "52.0k", "≥ 3.64M", ""],
    ]);
    expect(tokensAsked(fetcher)).toEqual([QUERY("skill"), QUERY("draft"), QUERY("skill"), QUERY("skill", "dt-overview/other.md"), QUERY("draft", "dt-overview/other.md")]);
  });

  it("keeps a draft the rows do not name, links nothing it cannot find, and counts unreadable lines", async () => {
    tokensServer({ draft: BY_DRAFT, "draft|gone.md": tokensAnswer({ rows: [tokensRow("gone.md", { total: 3, input: 3 })], summary: tokensRow("all", { total: 3, input: 3 }), lines: 1, skipped_lines: 1 }) });
    const { router } = await tokensAt("/corpus/tokens?draft=gone.md");
    expect(chooser().value).toBe("gone.md");
    expect([...chooser().options].map((found) => found.value)).toEqual(["", "dt-overview/survey.md", "dt-overview/other.md", "gone.md"]);
    expect(document.querySelector("[data-tokens-row] a")).toBeNull();
    expect(document.querySelector("[data-tokens-lines]")?.textContent?.trim()).toBe("content/tokens.jsonl · 1 line, 1 unreadable");
    chooser().value = "";
    chooser().dispatchEvent(new Event("change"));
    await settle();
    expect(router.currentRoute.value.query.draft).toBeUndefined();
  });

  it("fills the draft chooser itself when no menu is open to read the drafts", async () => {
    const fetcher = tokensServer({ draft: BY_DRAFT, skill: BY_SKILL });
    await mountWithApp(AppShell, {}, "/corpus/tokens?by=skill");
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1024);
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("[data-corpus-menu]")).toBeNull();
    await vi.waitFor(() => expect([...chooser().options].map((found) => found.value)).toEqual(["", "dt-overview/survey.md", "dt-overview/other.md"]));
    expect(tokensAsked(fetcher).sort()).toEqual([QUERY("draft"), QUERY("skill")]);
  });

  it("names the mark command when the log is empty", async () => {
    tokensServer();
    await tokensAt();
    expect(document.querySelector("[data-tokens-table]")).toBeNull();
    expect(document.querySelector("[data-tokens-empty]")?.textContent).toContain("chitragupta draft tokens mark");
    expect([...document.querySelectorAll("[data-corpus-menu] a")].find((link) => link.textContent?.includes("Tokens"))?.textContent?.trim()).toBe("Tokens");
  });
});
