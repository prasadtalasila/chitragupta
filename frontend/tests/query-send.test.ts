import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import { LAST_DRAFT_KEY } from "@/workspace/modes";

import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { NOTES, SECOND, SURVEY } from "./outline-data";
import { button, page, press, queryAt, rested, stubQueryPage, words } from "./query-dom";
import { OVERVIEW, posted, QUERY, queryRun, SYNC, WINDOWED } from "./query-data";
import { dossierList } from "./runs-data";

const SEND = "/api/draft/query/send";
const TARGETS = "/api/draft/dossier/pick-targets";
const EXPECT = "e".repeat(64);
const PICKS = [`- \`${SYNC}\`, p. 1: Passage 1: a stale twin drifts.`];

// The last one's draft was deleted, so nothing can be sent to it.
const LISTED = dossierList(["survey", "notes", "gone"]);
LISTED.dossiers.at(-1)!.draft_missing = true;

type Handler = (url: URL, body: Record<string, unknown> | null) => unknown;

function targets(url: URL, fields: Record<string, unknown> = {}) {
  const section = (number: number, heading: string) => ({ number, heading, picks: 0, in_outline: true, in_draft: true });
  return answer({ targets: { draft: url.searchParams.get("draft"), dossier: true, outline: "content/dossiers/survey/outline.md", outline_exists: true, draft_exists: true, sections: [section(1, "1. Introduction"), section(2, SECOND)], ...fields }, expect: EXPECT, undossiered: [] });
}

function sentAnswer(body: Record<string, unknown> | null, fields: Record<string, unknown> = {}) {
  return answer({ draft: body!.draft, outline: "content/dossiers/survey/outline.md", heading: body!.heading, queries: [`- ${QUERY}`], picks: PICKS, skeleton: false, applied: body!.apply, expect: "f".repeat(64), ...fields });
}

function sendAt(routes: Record<string, Handler> = {}, run?: Handler) {
  return queryAt(`/corpus/query?q=${QUERY}`, {
    "/api/draft/dossier/list": () => answer(LISTED),
    [TARGETS]: (url) => targets(url),
    send: (_url, body) => sentAnswer(body),
    ...(run && { run }),
    ...routes,
  });
}

function dialog(): HTMLElement {
  return document.querySelector<HTMLElement>("[data-send-dialog]")!;
}

function select(name: string): HTMLSelectElement {
  return dialog().querySelector<HTMLSelectElement>(`select[name="${name}"]`)!;
}

async function choose(name: string, value: string): Promise<void> {
  select(name).value = value;
  select(name).dispatchEvent(new Event("change"));
  await rested();
}

async function opened(): Promise<void> {
  (page().querySelector("input[type=checkbox]") as HTMLElement).click();
  await settle();
  await press("Send to section…");
}

function said(selector: string): string | undefined {
  return dialog().querySelector(selector)?.textContent?.replace(/\s+/g, " ").trim();
}

beforeEach(stubQueryPage);
afterEach(() => {
  unmountAll();
  buffers.clear();
});

describe("Send to section", () => {
  it("is off until a passage is ticked", async () => {
    await sendAt();
    expect(button("Send to section…").getAttribute("aria-disabled")).toBe("true");
    await press("Send to section…");
    expect(dialog()).toBeNull();
    await opened();
    expect(dialog()).not.toBeNull();
  });

  it("offers the drafts with a dossier, the last one used chosen, and its sections", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, SURVEY);
    await sendAt();
    await opened();
    expect([...select("draft").options].map((option) => option.value)).toEqual(["", SURVEY, NOTES]);
    expect(select("draft").value).toBe(SURVEY);
    expect([...select("section").options].map((option) => option.textContent?.trim())).toEqual(["Choose a section", "1. Introduction", SECOND]);
    expect(button("Send", dialog()).disabled).toBe(true);
  });

  it("starts with no draft chosen when the last one is gone", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, "content/drafts/gone.md");
    await sendAt();
    await opened();
    expect([select("draft").value, select("section").disabled]).toEqual(["", true]);
    await choose("draft", NOTES);
    expect(localStorage.getItem(LAST_DRAFT_KEY)).toBe(NOTES);
    await choose("draft", "");
    expect(select("section").disabled).toBe(true);
  });

  it("lists the exact lines, then writes them with the same expect, and says where they went", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, SURVEY);
    const { fetcher } = await sendAt();
    await opened();
    await choose("section", SECOND);
    expect(said("[data-send-lines]")).toBe(`Will be added to outline.md queries:- ${QUERY} picks:${PICKS[0]}`);
    expect(document.querySelector<HTMLElement>("[data-send-lines]")!.tabIndex).toBe(0);
    await press("Send", dialog());
    const [shown, applied] = posted(fetcher, SEND);
    expect(shown).toMatchObject({ query: QUERY, draft: SURVEY, heading: SECOND, expect: EXPECT, apply: false, refs: [{ citekey: SYNC, kind: "passage" }] });
    expect(applied).toEqual({ ...shown, apply: true });
    expect(dialog()).toBeNull();
    const toast = document.querySelector("[data-toast]")!;
    expect(toast.textContent).toContain(`Added to §2 ${SECOND}`);
    expect(toast.textContent).toContain("Open outline");
    expect(useShellStore().toast!.to).toMatch(/\?step=outline&retrieval=open$/);
    expect(useConsoleStore().last).toMatchObject({ title: `webapp: send a query to ${SECOND}`, text: `- ${QUERY}\n${PICKS[0]}`, failed: false });
  });

  it("says when everything is there already", async () => {
    await sendAt({ send: (_url, body) => sentAnswer(body, { queries: [], picks: [] }) });
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    expect(said("[role=status]")).toBe("Already there. Nothing would be added.");
    expect(button("Send", dialog()).disabled).toBe(true);
  });

  it("says that a missing outline is built from the draft's headings first", async () => {
    await sendAt({ send: (_url, body) => sentAnswer(body, { skeleton: true, picks: [] }) });
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    expect(dialog().textContent).toContain("There is no outline yet, so it is built from the draft's headings first.");
    expect(said("[data-send-lines]")).not.toContain("picks:");
  });

  it.each([
    "This changed after you confirmed it. Look again before you go on.",
    `\`${SECOND}\` is in the outline twice. Rename one of them first.`,
    "The paper's text changed since it was shown; open it again.",
  ])("shows the server's sentence and stays open: %s", async (message) => {
    const refusal = () => answer({ refusal: { reason: "conflict", message, exit_code: 1 } }, 409);
    await sendAt({ send: (_url, body) => (body!.apply ? refusal() : sentAnswer(body)) });
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    await press("Send", dialog());
    expect(said("[role=alert]")).toBe(message);
    await choose("section", "1. Introduction");
    expect(said("[role=alert]")).toBeUndefined();
  });

  it("looks at the outline again when a section is chosen after a refusal", async () => {
    let expects = EXPECT;
    const { fetcher } = await sendAt({
      [TARGETS]: async (url) => ({ ...(await targets(url)), json: async () => ({ ...((await (await targets(url)).json()) as object), expect: expects }) }),
      send: (_url, body) => (body!.apply && body!.expect === EXPECT ? answer({ refusal: { reason: "conflict", message: "Changed.", exit_code: 1 } }, 409) : sentAnswer(body)),
    });
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    await press("Send", dialog());
    expects = "a".repeat(64);
    await choose("section", SECOND);
    await press("Send", dialog());
    expect(posted(fetcher, SEND).at(-1)).toMatchObject({ expect: expects, apply: true });
    expect(dialog()).toBeNull();
  });

  it("shows why the lines or the sections could not be read", async () => {
    let fails = true;
    await sendAt({ [TARGETS]: (url) => (fails ? Promise.reject(new TypeError("network")) : targets(url)), send: () => answer({ refusal: { reason: "conflict", message: "Twice.", exit_code: 1 } }, 409) });
    await opened();
    await choose("draft", SURVEY);
    expect(said("[role=alert]")).toBe("The server is not answering.");
    fails = false;
    await choose("draft", NOTES);
    await choose("section", SECOND);
    expect(said("[role=alert]")).toBe("Twice.");
    expect(button("Send", dialog()).disabled).toBe(true);
  });

  it("says when the drafts could not be listed, or when none has a dossier", async () => {
    await sendAt({ "/api/draft/dossier/list": () => Promise.reject(new TypeError("network")) });
    await opened();
    expect(said("[role=alert]")).toBe("The server is not answering.");
    unmountAll();
    await sendAt({ "/api/draft/dossier/list": () => answer(dossierList([])) });
    await opened();
    expect(dialog().textContent).toContain("No draft has a dossier yet. Start one from Home.");
  });

  it("is off while the outline has unsaved edits in this tab", async () => {
    buffers.set(bufferKey(SURVEY, "outline.md"), { text: "x", expect: EXPECT });
    await sendAt();
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    expect(dialog().textContent).toContain("Save or discard the outline first");
    expect(button("Send", dialog()).disabled).toBe(true);
  });

  it("sends the query alone when nothing can be picked, and says so", async () => {
    const { fetcher } = await sendAt({ send: (_url, body) => sentAnswer(body, { picks: [] }) }, () => answer(queryRun({ papers: [WINDOWED] })));
    await press("Send to section…");
    expect(dialog().textContent).toContain("Nothing in this result can be picked, so the query is sent alone.");
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    expect(posted(fetcher, SEND)[0]).toMatchObject({ refs: [] });
  });

  it.each(["an answer", "a failure"])("drops %s about a section chosen before, and closes on Cancel", async (kind) => {
    let first!: (value: unknown) => void;
    let fail!: (reason: Error) => void;
    const { fetcher } = await sendAt({ send: (_url, body) => (body!.heading === SECOND ? new Promise((done, failed) => ([first, fail] = [done, failed])) : sentAnswer(body, { picks: [] })) });
    await opened();
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    await choose("section", "1. Introduction");
    if (kind === "a failure") fail(new TypeError("network"));
    else first(await sentAnswer({ draft: SURVEY, heading: SECOND, apply: false }, { queries: ["- late"] }));
    await rested();
    expect(said("[data-send-lines]")).not.toContain("late");
    expect(said("[role=alert]")).toBeUndefined();
    await press("Cancel", dialog());
    expect(dialog()).toBeNull();
    expect(posted(fetcher, SEND).some((body) => body.apply)).toBe(false);
  });

  it("sends the ticked passages alone", async () => {
    const { fetcher } = await sendAt();
    (page().querySelector(`input[aria-label="Tick passage 3, ${OVERVIEW}"]`) as HTMLElement).click();
    await settle();
    await press("Send to section…");
    await choose("draft", SURVEY);
    await choose("section", SECOND);
    expect((posted(fetcher, SEND)[0]!.refs as { citekey: string }[]).map((ref) => ref.citekey)).toEqual([OVERVIEW]);
    expect(words("[data-query-notice]")).toEqual([]);
  });
});
