import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { applyEvent, type Conversation } from "@/agent/reduce";
import * as client from "@/api/client";
import type { AgentEvent, SummaryEvent } from "@/api/generated/webapp/agent-event";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useQueryStore } from "@/stores/query";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { approvalCard, FACTORY, OVERVIEW, posted, QUERY, queryServer, SYNC } from "./query-data";

const ASK = "/api/agent/summary";
const CARD = approvalCard();
const ID = "0123456789abcdef";

let observer: ReturnType<typeof stubResizeObserver>;
let seq = 10;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  seq = 10;
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
});

afterEach(unmountAll);

async function rested() {
  await vi.dynamicImportSettled();
  await settle();
}

async function queryAt(ask: (body: Record<string, unknown> | null) => unknown = () => answer({ id: ID }, 202), width = 1440) {
  const fetcher = queryServer({ [ASK]: (_url, body) => ask(body), "/api/agent/interrupt": () => answer({}, 202) });
  const mounted = await mountWithApp(AppShell, {}, `/corpus/query?q=${QUERY}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } });
  useConnectionStore().link = "connected";
  await rested();
  await rested();
  return { ...mounted, fetcher, agent };
}

function find<T extends HTMLElement>(selector: string): T {
  return document.querySelector<T>(`[data-query-page] ${selector}`)!;
}

function words(selector: string): string | undefined {
  return find(selector)?.textContent!.replace(/\s+/g, " ").trim();
}

function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-query-page] button")].find((found) => found.textContent?.trim() === name)!;
}

function told(fields: Partial<SummaryEvent> = {}): SummaryEvent {
  seq += 1;
  const given = [{ citekey: SYNC, kind: "passage" as const, index: 11, digest: "1".repeat(64) }];
  return { kind: "summary", seq, agent: null, id: ID, state: "writing", query: QUERY, mode: "keyword", collection: null, given, text: "", check: null, why: null, saved: null, ...fields };
}

async function tell(...events: AgentEvent[]): Promise<void> {
  for (const event of events) applyEvent(useAgentStore().$state as Conversation, event);
  await settle();
}

const DONE: Partial<SummaryEvent> = { state: "done", text: `Twins drift [@${SYNC}, p. 1].`, check: { words: 2, limit: 200, too_long: false, unknown: [] } };

describe("asking for a summary", () => {
  it("posts every passage shown in one click, and opens the Agent pane", async () => {
    const { fetcher } = await queryAt();
    useLayoutStore().setCollapsed("agent", true);
    button("Summarise with agent").click();
    await rested();
    const [body] = posted(fetcher, ASK);
    expect(body).toMatchObject({ query: QUERY, mode: "keyword" });
    expect((body!.refs as { citekey: string }[]).map((ref) => ref.citekey)).toEqual([SYNC, SYNC, OVERVIEW]);
    expect(Object.keys((body!.refs as object[])[0]!)).toEqual(["citekey", "kind", "index", "digest"]);
    expect(Object.keys(body!).sort()).toEqual(["mode", "query", "refs", "tab", "words"]);
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it("leaves a narrow screen where it is", async () => {
    const { fetcher, router } = await queryAt(undefined, 375);
    button("Summarise with agent").click();
    await rested();
    expect(posted(fetcher, ASK)).toHaveLength(1);
    expect(router.currentRoute.value.query.pane).toBeUndefined();
  });

  it("posts the ticked passages alone, with the chosen model and effort", async () => {
    const { fetcher, agent } = await queryAt();
    agent.choice = { model: "m", effort: "low" };
    useQueryStore().toggle(3);
    button("Summarise with agent").click();
    await rested();
    expect(posted(fetcher, ASK)[0]).toMatchObject({ model: "m", effort: "low", refs: [{ citekey: OVERVIEW }] });
  });

  it("attaches afresh and asks once more when the server let the session go", async () => {
    let calls = 0;
    const { fetcher, agent } = await queryAt(() => ((calls += 1) === 1 ? answer({ detail: "this tab has no agent session; open one first" }, 404) : answer({ id: ID }, 202)));
    const attach = vi.spyOn(agent, "attach").mockResolvedValue();
    button("Summarise with agent").click();
    await rested();
    expect(attach).toHaveBeenCalledOnce();
    expect(posted(fetcher, ASK)).toHaveLength(2);
    expect(find("[data-query-notice]")).toBeNull();
  });

  it.each([
    [{ detail: "This conversation is handed a draft. Take it back before you summarise." }, 409, "This conversation is handed a draft. Take it back before you summarise."],
    [{ refusal: { reason: "conflict", message: "The paper's text changed since it was shown; open it again.", exit_code: 1 } }, 409, "The paper's text changed since it was shown; open it again."],
  ])("says why it could not ask", async (body, status, said) => {
    await queryAt(() => answer(body, status));
    button("Summarise with agent").click();
    await rested();
    expect(words("[data-query-notice]")).toBe(said);
    expect(button("Summarise with agent").getAttribute("aria-disabled")).toBeNull();
  });

  it("is off, with the reason, while the agent cannot take it", async () => {
    const { agent, fetcher } = await queryAt();
    const why = async (change: () => void) => {
      change();
      await settle();
      const found = button("Summarise with agent");
      expect(found.getAttribute("aria-disabled")).toBe("true");
      found.click();
      return document.getElementById(found.getAttribute("aria-describedby")!)?.textContent?.trim();
    };
    expect(await why(() => (agent.running = true))).toBe("The agent is busy. Wait for it, or stop it.");
    expect(await why(() => (agent.pending = [CARD]))).toBe("Answer the agent's question first.");
    expect(await why(() => (useConnectionStore().link = "offline"))).toBe("The agent is not connected.");
    expect(await why(() => {
      useConnectionStore().link = "connected";
      agent.superseded = true;
    })).toBe("The agent is not connected.");
    expect(await why(() => {
      agent.$patch({ running: false, pending: [], superseded: false });
      agent.session!.binding = { draft: "content/drafts/a.md", new: false, snapshot: null, gate: "pass" };
    })).toBe("The conversation is handed a draft. Take it back first.");
    await rested();
    expect(posted(fetcher, ASK)).toEqual([]);
  });
});

describe("the summary box", () => {
  it("says the agent is writing, with Stop, then shows what it wrote", async () => {
    const { fetcher } = await queryAt();
    expect(find("[data-query-summary]")).toBeNull();
    await tell(told());
    expect(words("[data-query-summary]")).toContain("The agent is writing…");
    button("Stop").click();
    await rested();
    expect(posted(fetcher, "/api/agent/interrupt")).toHaveLength(1);
    await tell(told(DONE));
    expect(words("[data-summary-text]")).toBe(`Twins drift [@${SYNC}, p. 1].`);
    expect(words("[data-query-summary]")).toContain("Written by the agent from 1 passage · check it against them");
    expect(button("Stop")).toBeUndefined();
    const parts = [...document.querySelectorAll("[data-query-actions], [data-query-summary], [data-query-count]")].map((found) => Object.keys((found as HTMLElement).dataset)[0]);
    expect(parts).toEqual(["queryActions", "querySummary", "queryCount"]);
  });

  it("says the agent waits for an answer while it does", async () => {
    const { agent } = await queryAt();
    await tell(told());
    agent.pending = [CARD];
    await settle();
    expect(words("[data-query-summary]")).toContain("The agent is waiting for your answer in the Agent pane.");
  });

  it("shows markup as characters", async () => {
    await queryAt();
    await tell(told({ ...DONE, text: '<img src=x onerror="1"> ![a](http://x/y.png) **bold**' }));
    expect(words("[data-summary-text]")).toBe('<img src=x onerror="1"> ![a](http://x/y.png) **bold**');
    expect(find("[data-summary-text] img")).toBeNull();
  });

  it("marks thin evidence, and scrolls to a cited paper of the result", async () => {
    await queryAt();
    await tell(told({ ...DONE, text: `Thin evidence. Only one paper [@${SYNC}; @${FACTORY}].` }));
    expect(words("[data-summary-thin]")).toBe("Thin evidence");
    expect(words("[data-summary-text]")).toBe(`Thin evidence. Only one paper [@${SYNC}; @${FACTORY}].`);
    const links = [...document.querySelectorAll<HTMLButtonElement>("[data-summary-text] button")];
    expect(links.map((link) => link.textContent)).toEqual([`@${SYNC}`]);
    const scrolled = vi.fn();
    find(`[data-citekey="${SYNC}"]`).scrollIntoView = scrolled;
    links[0]!.click();
    expect(scrolled).toHaveBeenCalled();
    expect(document.activeElement).toBe(find(`[data-citekey="${SYNC}"] h3 a`));
  });

  it("warns of papers it was not given and of a summary that is too long", async () => {
    await queryAt();
    await tell(told({ ...DONE, check: { words: 240, limit: 150, too_long: true, unknown: [FACTORY, "unlisted"] } }));
    expect(words("[data-summary-unknown]")).toBe(`Cites papers it was not given: ${FACTORY}, unlisted.`);
    expect(words("[data-summary-long]")).toBe("Longer than 150 words (240).");
  });

  it("says why there is none, and can ask again", async () => {
    const { fetcher } = await queryAt();
    await tell(told(), told({ state: "failed", why: "The turn was stopped before the summary was finished." }));
    expect(words("[data-query-summary]")).toContain("No summary: The turn was stopped before the summary was finished.");
    button("Summarise again").click();
    await rested();
    expect(posted(fetcher, ASK)).toHaveLength(1);
  });

  it("says once why neither Summarise can be asked", async () => {
    const { agent } = await queryAt();
    await tell(told(DONE));
    agent.$patch({ session: { ...SESSION, binding: { draft: "content/drafts/a.md", new: false, snapshot: null, gate: "pass" } } });
    await rested();
    const why = "The conversation is handed a draft. Take it back first.";
    expect(button("Summarise again").disabled).toBe(true);
    expect(document.getElementById(button("Summarise again").getAttribute("aria-describedby")!)!.textContent).toBe(why);
    expect(words("")!.split(why)).toHaveLength(2);
  });

  it("ends its waiting when the server goes, the page is superseded, or the agent's process is another", async () => {
    await queryAt();
    await tell(told(), { kind: "closed", seq: 90, agent: null, why: "server_stopping" });
    expect(words("[data-query-summary]")).toContain("No summary: The conversation ended before the summary was finished.");
    await tell(told({ id: "b".repeat(16), seq: 91 }), { ...SESSION, seq: 2 } as AgentEvent);
    expect(words("[data-query-summary]")).toContain("No summary: The conversation ended before the summary was finished.");
  });

  it("keeps a finished summary through both", async () => {
    await queryAt();
    await tell(told(DONE), { kind: "closed", seq: 90, agent: null, why: "superseded" }, { ...SESSION, seq: 2 } as AgentEvent);
    expect(words("[data-summary-text]")).toContain("Twins drift");
  });

  it("belongs to its query and mode, and a page that opens during the turn shows it", async () => {
    const { router } = await queryAt();
    await tell(told({ query: "another" }));
    expect(find("[data-query-summary]")).toBeNull();
    await tell(told(DONE));
    expect(find("[data-query-summary]")).not.toBeNull();
    await router.push(`/corpus/query?q=${QUERY}&mode=semantic`);
    await rested();
    expect(find("[data-query-summary]")).toBeNull();
  });

  it("is hidden by its button until another is asked for", async () => {
    await queryAt();
    await tell(told(DONE));
    button("Hide").click();
    await settle();
    expect(find("[data-query-summary]")).toBeNull();
    await tell(told({ id: "c".repeat(16) }));
    expect(find("[data-query-summary]")).not.toBeNull();
  });
});
