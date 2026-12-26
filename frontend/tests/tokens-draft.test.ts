import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding, text } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { menu, stepButton, stepsAt } from "./steps-dom";
import { SESSIONS, tokensAnswer, tokensAsked, tokensRow } from "./tokens-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function tiles(): string[] {
  return [...document.querySelectorAll("[data-tokens-tile]")].map((found) => [...found.querySelectorAll("p")].map((line) => line.textContent!.trim()).join(" "));
}

function sessionRows(): string[][] {
  return [...document.querySelectorAll("[data-tokens-session]")].map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
}

describe("the draft's Cost › Tokens", () => {
  it("puts a Cost group between Review and Backup with Tokens and the draft's total", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { tokens: SESSIONS });
    expect(menu()).toEqual([
      "Prepare: ✓Scope, done: –Outline, not used",
      "Draft: –Skeleton, not used: ○Content, pending: References: Render",
      "Review: Style: Text overlap: ✓Report, done",
      "Cost: Tokens, ≥ 3.64M",
      "Backup: Snapshot: Versions: Roll back: Restore: Reviewer copy",
    ]);
    expect(tokensAsked(fetcher)).toEqual([`/api/draft/tokens/show?${new URLSearchParams({ draft: DRAFT, by: "session" })}`]);
  });

  it("shows the three tiles and one row per session, and no money", async () => {
    const { router } = await stepsAt(observer, 1440, { tokens: SESSIONS });
    stepButton("tokens").click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("tokens");
    expect(document.querySelector('[data-pane="step"] [data-screen-heading]')?.textContent).toBe("Tokens · Twins at a glance");
    expect(tiles()).toEqual(["≥ 3.64M tokens spent on this draft", "3 sessions · 3 harnesses", "52.0k output tokens (1%)"]);
    expect(sessionRows()).toEqual([
      ["2026-12-11 14:31", "Claude Code", "claude-sonnet-5-5", "high", "draft-reviser", "384,016", "3,000", "387,016", ""],
      ["2026-12-09 10:02", "Codex", "qwen3.6-35b-a3b", "not recorded", "draft-reviser", "377,749", "5,521", "383,270", ""],
      ["2026-12-02 16:40", "OpenCode", "qwen3.6-35b-a3b", "not recorded", "textbook-chapter-writer", "2,830,000", "43,479", "≥ 2,873,479", "last call or two missing"],
    ]);
    expect(text()).toContain("Input = fresh + cache read + cache write");
    expect(text()).toContain(`tokens show --draft ${DRAFT} --by session`);
    expect(text()).not.toMatch(/\$|USD|12\.5|0\.42/);
  });

  it("marks the draft's figure from a Codex session and says what may be missing", async () => {
    const summary = { ...SESSIONS.summary, subagents_unknown: true };
    await stepsAt(observer, 1440, { tokens: tokensAnswer({ ...SESSIONS, summary }) }, "?step=tokens");
    expect(tiles()[0]).toBe("≥ 3.64M † tokens spent on this draft");
    expect(document.querySelector("[data-tokens-subagents]")?.textContent).toContain("subagent threads");
  });

  it("stars the draft's figure and says why when it includes earlier session work", async () => {
    const summary = { ...SESSIONS.summary, includes_earlier: true };
    await stepsAt(observer, 1440, { tokens: tokensAnswer({ ...SESSIONS, summary }) }, "?step=tokens");
    expect(tiles()[0]).toBe("≥ 3.64M * tokens spent on this draft");
    expect(document.querySelector("[data-tokens-earlier]")?.textContent).toContain("no start line bounds it");
    expect(document.querySelector("[data-tokens-subagents]")).toBeNull();
  });

  it("names the mark command when no tokens are recorded for the draft", async () => {
    await stepsAt(observer, 1440, { tokens: tokensAnswer({ by: "session" }) }, "?step=tokens");
    expect(menu()).toContain("Cost: Tokens");
    expect(document.querySelector("[data-tokens-tile]")).toBeNull();
    expect(document.querySelector("[data-tokens-empty]")?.textContent).toContain("chitragupta draft tokens mark");
    expect(document.querySelector("[data-tokens-empty]")?.textContent).toContain("writing and revising skill");
  });

  it("reads the log only while the menu shows Tokens", async () => {
    localStorage.setItem(`chitragupta.steps.${DRAFT}`, '["scope"]');
    const { fetcher, router } = await stepsAt(observer, 1440, { tokens: SESSIONS });
    expect(menu().some((group) => group.startsWith("Cost"))).toBe(false);
    expect(tokensAsked(fetcher)).toEqual([]);
    await router.replace({ query: { step: "tokens" } });
    await settle();
    expect(menu()).toContain("Cost: Tokens, ≥ 3.64M");
    await router.replace({ query: { step: "scope" } });
    await settle();
    expect(tokensAsked(fetcher)).toHaveLength(1);
  });

  it("writes one session and one harness in the singular, and leaves a missing model blank", async () => {
    const one = tokensRow("s-9", { input: 10, output: 5, total: 15, harness: "other", ended: "2026-12-10T09:00:00Z" });
    await stepsAt(observer, 1440, { tokens: tokensAnswer({ by: "session", rows: [one], summary: { ...one, key: "all" }, lines: 2 }) }, "?step=tokens");
    expect(tiles()).toEqual(["15 tokens spent on this draft", "1 session · 1 harness", "5 output tokens (33%)"]);
    expect(sessionRows()).toEqual([["2026-12-10 09:00", "other", "", "not recorded", "", "10", "5", "15", ""]]);
  });

  it("says so when the server is not answering", async () => {
    await stepsAt(observer, 1440, { tokens: "offline" }, "?step=tokens");
    expect(text()).toContain("The server is not answering.");
  });

  it("says why when the log cannot be read", async () => {
    await stepsAt(observer, 1440, { tokens: 500 }, "?step=tokens");
    await vi.waitFor(() => expect(document.querySelector("[data-tokens-problem]")?.textContent).toContain("could not load"));
  });
});
