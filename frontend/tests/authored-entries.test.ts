import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { Refusal } from "@/api/client";
import { writeProblem } from "@/api/problems";
import ConfirmWrite from "@/authored/ConfirmWrite.vue";
import GenreCards from "@/landing/GenreCards.vue";
import PaperReader from "@/paper/PaperReader.vue";
import AgendaList from "@/steps/AgendaList.vue";
import { useShellStore } from "@/stores/shell";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { OVERVIEW, served, stubPage } from "./paper-dom";
import { FILED as FILED_AGENDA } from "./steps-data";

const WAIT = { timeout: 10_000 };
vi.setConfig({ testTimeout: 15_000 });

const DRAFT = "content/drafts/dt-overview/survey.md";
const ENVELOPE = { command: "c", version: "1", notes: [] };
const CONFIRMED = { title: "Sure?", text: "It writes.", details: [], choices: null, expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
const AGENDA = { path: "content/review/a.agenda.json", filed_at: "t", older_than_draft: false, items: [{ id: "a1", class: "missing-citekey", summary: "A missing citekey", section: null, citekey: null, unattended: false, reading: null }, { id: "a2", class: "prose", summary: "A prose finding", section: null, citekey: null, unattended: false, reading: null }] };
const FILED = { payload: FILED_AGENDA, snapshot: null, gate: null };
const STARTED = { payload: { ...ENVELOPE, verb: "draft spec init", path: "p", book: "content/drafts/mine", scaffolded: [] }, snapshot: null, gate: null };
const SUMMED = { payload: { ...ENVELOPE, verb: "draft tldr write", path: "p" }, snapshot: null, gate: null };

function server(writes: Record<string, () => Promise<unknown>>) {
  const fetcher = vi.fn((path: string) => {
    if (path === "/api/confirm") return answer(CONFIRMED);
    if (path in writes) return writes[path]!();
    if (path.startsWith("/api/paper")) return served(path);
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function go(): HTMLButtonElement {
  return document.querySelector("[data-confirm-go]") as HTMLButtonElement;
}

async function confirmedOnly(): Promise<void> {
  await vi.waitFor(() => expect(go()?.disabled).toBe(false), { timeout: 2000 });
}

async function confirmed(): Promise<void> {
  await vi.waitFor(() => expect(go()?.disabled).toBe(false), { timeout: 2000 });
  go().click();
}

function sentTo(fetcher: ReturnType<typeof server>, path: string): unknown[] {
  return (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

beforeEach(() => {
  stubPage();
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});

afterEach(unmountAll);

describe("Accept finding", () => {
  it("accepts one finding through its confirmation and says so, or says the refusal", async () => {
    const accepted = vi.fn();
    const fetcher = server({ "/api/review/agenda/accept": () => answer(FILED) });
    await mountWithApp({ components: { AgendaList, ConfirmWrite }, template: `<AgendaList :agenda="agenda" draft="${DRAFT}" @accepted="accepted" /><ConfirmWrite />`, setup: () => ({ agenda: AGENDA, accepted }) });
    (document.querySelector('[aria-label="Accept finding: A missing citekey"]') as HTMLButtonElement).click();
    await confirmed();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Accepted: A missing citekey"), WAIT);
    expect(sentTo(fetcher, "/api/review/agenda/accept")).toEqual([{ draft: DRAFT, accept: ["a1"], expect: "e".repeat(64) }]);
    expect(accepted).toHaveBeenCalledOnce();
    server({ "/api/review/agenda/accept": () => answer({ refusal: { reason: "refused", message: "Not acceptable.", exit_code: 1 } }, 422) });
    (document.querySelector('[aria-label="Accept finding: A prose finding"]') as HTMLButtonElement).click();
    await confirmed();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Not acceptable."), WAIT);
    (document.querySelector('[aria-label="Accept finding: A prose finding"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-cancel]")).not.toBeNull(), WAIT);
    (document.querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(accepted).toHaveBeenCalledOnce();
  });

  it("says when no agenda is filed", async () => {
    await mountWithApp(AgendaList, { agenda: null, draft: DRAFT });
    expect(document.body.textContent).toContain("No agenda filed for this draft.");
  });
});

describe("the Book card", () => {
  it("starts a book from the folder the person types, then opens it", async () => {
    const fetcher = server({ "/api/draft/spec/init": () => answer(STARTED) });
    const { router } = await mountWithApp({ components: { GenreCards, ConfirmWrite }, template: "<GenreCards /><ConfirmWrite />" }, {}, "/");
    (document.querySelector('[data-genre="book"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect((document.querySelector('[data-confirm-write] input[name="book"]') as HTMLInputElement)?.value).toBe("content/drafts/"), WAIT);
    await confirmedOnly();
    const input = document.querySelector('[data-confirm-write] input[name="book"]') as HTMLInputElement;
    input.value = "content/drafts/mine";
    input.dispatchEvent(new Event("input"));
    await settle();
    await confirmed();
    await vi.waitFor(() => expect(useShellStore().said).not.toBe(""), WAIT);
    expect(useShellStore().said).toBe("Started the book.");
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/book/content/drafts/mine"), WAIT);
    expect(sentTo(fetcher, "/api/draft/spec/init")).toEqual([{ book: "content/drafts/mine", expect: "e".repeat(64) }]);
  });

  it("says the core's refusal, and nothing when cancelled", async () => {
    server({ "/api/draft/spec/init": () => answer({ refusal: { reason: "conflict", message: "spec.md exists.", exit_code: 1 } }, 409) });
    await mountWithApp({ components: { GenreCards, ConfirmWrite }, template: "<GenreCards /><ConfirmWrite />" }, {}, "/");
    (document.querySelector('[data-genre="book"]') as HTMLButtonElement).click();
    await confirmed();
    await vi.waitFor(() => expect(useShellStore().said).toBe("spec.md exists."), WAIT);
    useShellStore().said = "";
    (document.querySelector('[data-genre="book"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-cancel]")).not.toBeNull(), WAIT);
    (document.querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(useShellStore().said).toBe("");
  });
});

describe("Write summary", () => {
  it("sends the person's own words for the paper, from a text area", async () => {
    const fetcher = server({ "/api/draft/tldr/write": () => answer(SUMMED) });
    await mountWithApp({ components: { PaperReader, ConfirmWrite }, template: `<PaperReader citekey="${OVERVIEW}" /><ConfirmWrite />` });
    await vi.waitFor(() => expect(document.querySelector("[data-write-summary]")).not.toBeNull(), WAIT);
    (document.querySelector("[data-write-summary]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] textarea")).not.toBeNull(), WAIT);
    const area = document.querySelector("[data-confirm-write] textarea") as HTMLTextAreaElement;
    area.value = "Twins close the loop.";
    area.dispatchEvent(new Event("input"));
    await settle();
    await confirmed();
    await vi.waitFor(() => expect(useShellStore().said).toBe(`Summary of ${OVERVIEW} written.`), WAIT);
    expect(sentTo(fetcher, "/api/draft/tldr/write")).toEqual([{ citekey: OVERVIEW, summary: "Twins close the loop.", expect: "e".repeat(64) }]);
  });

  it("says a refusal, and nothing when cancelled", async () => {
    server({ "/api/draft/tldr/write": () => answer({ refusal: { reason: "refused", message: "No parsed text.", exit_code: 1 } }, 422) });
    await mountWithApp({ components: { PaperReader, ConfirmWrite }, template: `<PaperReader citekey="${OVERVIEW}" /><ConfirmWrite />` });
    await vi.waitFor(() => expect(document.querySelector("[data-write-summary]")).not.toBeNull(), WAIT);
    (document.querySelector("[data-write-summary]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] textarea")).not.toBeNull(), WAIT);
    const area = document.querySelector("[data-confirm-write] textarea") as HTMLTextAreaElement;
    area.value = "x";
    area.dispatchEvent(new Event("input"));
    await settle();
    await confirmed();
    await vi.waitFor(() => expect(useShellStore().said).toBe("No parsed text."), WAIT);
    useShellStore().said = "";
    (document.querySelector("[data-write-summary]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-cancel]")).not.toBeNull(), WAIT);
    (document.querySelector("[data-confirm-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(useShellStore().said).toBe("");
  });
});

describe("a write's problem", () => {
  it("is the core's refusal, or the server's silence", () => {
    expect(writeProblem(new Refusal("conflict", "Moved.", { reason: "conflict", message: "Moved.", exit_code: 1 }))).toBe("Moved.");
    expect(writeProblem(new Refusal("no answer"))).toBe("The server is not answering.");
  });
});
