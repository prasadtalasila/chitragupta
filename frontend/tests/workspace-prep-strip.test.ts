import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import PrepStrip from "@/workspace/PrepStrip.vue";
import { genreOf, handRequest, titleOnly, topicOf } from "@/workspace/prep";

import { SESSION, settle } from "./agent-dom";
import { stubLanding, settle as landed } from "./landing-dom";
import { calls, stepsAt } from "./steps-dom";
import { withToken } from "./agent-server";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { binding } from "./draft-dom";
import { DRAFT as SURVEY } from "./steps-data";

const DRAFT = "content/drafts/fresh/notes.md";
const SCOPE = "# Scope\n\n- genre: survey\n- reader: students\n";
const STEERING = "# Steering\n\n- Topic: battery twins (2026-12-13)\n";

type Files = Record<string, string | null>;

function serve(files: Files, text = "# Notes\n\n"): ReturnType<typeof vi.fn> {
  const fetcher = vi.fn(async (path: string) => {
    const url = new URL(path, "http://x");
    const body = (value: unknown, status = 200) => ({ ok: status < 300, status, json: () => Promise.resolve(value) });
    if (url.pathname === "/api/draft/text") return body({ draft: DRAFT, text, expect: "e".repeat(64) });
    if (url.pathname === "/api/draft/dossier/file") {
      const found = files[url.searchParams.get("name")!];
      return found == null ? body({ detail: "no such file" }, 404) : body({ draft: DRAFT, name: url.searchParams.get("name"), text: found, expect: "e".repeat(64), editable: true });
    }
    return body({ scope: "draft" });
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

async function strip(props: { marks?: Partial<Record<"scope" | "outline" | "evidence", "done" | "filled" | "empty">>; titleOnly?: boolean; bound?: boolean } = {}) {
  const selected = vi.fn();
  const mounted = await mountWithApp(PrepStrip, { draft: DRAFT, titleOnly: props.titleOnly ?? true, bound: props.bound ?? false, marks: { scope: "empty", outline: "empty", evidence: "empty", ...props.marks }, onSelect: selected });
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } });
  await settle();
  return { selected, agent, ...mounted };
}

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

describe("the prep strip", () => {
  it("shows only on a title-only draft the agent has not been handed", async () => {
    await strip();
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
    unmountAll();
    await strip({ titleOnly: false });
    expect(document.querySelector("[data-prep-strip]")).toBeNull();
    unmountAll();
    await strip({ bound: true });
    expect(document.querySelector("[data-prep-strip]")).toBeNull();
  });

  it("ticks the steps the marks say are done, and Basics always", async () => {
    await strip({ marks: { scope: "done", evidence: "done" } });
    const ticks = [...document.querySelectorAll("[data-prep-step]")].map((found) => [found.getAttribute("data-prep-step"), found.getAttribute("data-done")]);
    expect(ticks).toEqual([
      ["basics", "true"],
      ["scope", "true"],
      ["outline", "false"],
      ["evidence", "true"],
      ["hand", "false"],
    ]);
  });

  it("shows a filled-in step as half done, a done one as a tick and an empty one as a circle", async () => {
    await strip({ marks: { scope: "done", outline: "filled" } });
    const step = (id: string) => document.querySelector(`[data-prep-step="${id}"]`)!;
    expect(step("outline").getAttribute("data-done")).toBe("filled");
    expect(step("outline").textContent).toContain("◐");
    expect(step("outline").querySelector(".sr-only")!.textContent).toBe(", filled in, not run yet");
    expect(step("scope").textContent).toContain("✓");
    expect(step("scope").querySelector(".sr-only")!.textContent).toBe(", done");
    expect(step("evidence").textContent).toContain("○");
    expect(step("evidence").querySelector(".sr-only")!.textContent).toBe(", not done");
  });

  it("links a label to its step", async () => {
    const { selected } = await strip();
    for (const id of ["scope", "outline", "evidence"]) (document.querySelector(`[data-prep-link="${id}"]`) as HTMLElement).click();
    expect(selected.mock.calls).toEqual([["scope", {}], ["outline", {}], ["outline", { retrieval: "open" }]]);
    expect(document.querySelector('[data-prep-link="basics"]')).toBeNull();
  });

  it("hands the draft over and fills the request from the dossier, sending nothing", async () => {
    const fetcher = serve({ "scope.md": SCOPE, "steering.md": STEERING });
    const { agent } = await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(document.querySelector("[data-move-grant]")).toBeNull();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/agent/scope")).toBe(true);
    expect(agent.draftText).toBe(`Start a Survey in ${DRAFT} with the survey-writer skill. Topic: battery twins.`);
  });

  it("asks first when the agent writes another draft, and claims only once confirmed", async () => {
    const fetcher = serve({ "scope.md": SCOPE, "steering.md": STEERING });
    const { agent } = await strip();
    agent.$patch({ session: { ...SESSION, binding: binding("content/drafts/other.md") } });
    await settle();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(document.querySelector("[data-move-grant]")).not.toBeNull();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/agent/scope")).toBe(false);
    (document.querySelector("[data-move-grant]")?.previousElementSibling as HTMLElement).click();
    await settle();
    expect(document.querySelector("[data-move-grant]")).toBeNull();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/agent/scope")).toBe(false);
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    (document.querySelector("[data-move-grant]") as HTMLElement).click();
    await settle();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/agent/scope")).toBe(true);
    expect(agent.draftText).toBe(`Start a Survey in ${DRAFT} with the survey-writer skill. Topic: battery twins.`);
  });

  it("says so when the agent has the draft but the request could not be filled in", async () => {
    const fetcher = serve({ "steering.md": STEERING });
    const { agent } = await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/agent/scope")).toBe(true);
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("The agent writes this draft now, but its request could not be filled in.");
    expect(agent.draftText).toBe("");
  });

  it("says a refusal", async () => {
    const fetcher = vi.fn(async () => ({ ok: false, status: 409, json: () => Promise.resolve({ detail: "This draft is open for writing in another tab" }) }));
    vi.stubGlobal("fetch", fetcher);
    await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("another tab");
  });

  it("disables Hand to agent with no session", async () => {
    await strip();
    useAgentStore().session = null;
    await settle();
    expect((document.querySelector("[data-prep-hand]") as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("a hand-over that cannot fill its request", () => {
  it("says the text could not be read, not that the request could not be filled in", async () => {
    const fetcher = vi.fn(async (path: string) => {
      if (path.startsWith("/api/draft/text")) throw new TypeError("offline");
      return { ok: true, status: 200, json: () => Promise.resolve({ scope: "draft" }) };
    });
    vi.stubGlobal("fetch", fetcher);
    const { agent } = await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("The agent writes this draft now. Its text could not be read, so no request was added.");
    expect(agent.draftText).toBe("");
  });

  it("says nothing when the draft has prose", async () => {
    serve({ "scope.md": SCOPE }, "# Notes\n\nProse.\n");
    await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent ?? "").toBe("");
  });

  it("says so, without an unhandled rejection, when the prompt filler cannot load", async () => {
    vi.doMock("@/composables/useFillPrompt", () => {
      throw new Error("chunk failed");
    });
    serve({ "scope.md": SCOPE, "steering.md": STEERING });
    await strip();
    (document.querySelector("[data-prep-hand]") as HTMLElement).click();
    await settle();
    vi.doUnmock("@/composables/useFillPrompt");
    expect(document.querySelector('[role="alert"]')?.textContent).toContain("The agent writes this draft now, but its request could not be filled in.");
  });
});

describe("the request", () => {
  it("is title-only until there is prose", () => {
    expect(titleOnly("# T\n\n\n")).toBe(true);
    expect(titleOnly("\n# T\n")).toBe(true);
    expect(titleOnly("\\section{T}\n")).toBe(true);
    expect(titleOnly("# T\n\nText\n")).toBe(false);
    expect(titleOnly("")).toBe(false);
    expect(titleOnly("\n\n")).toBe(false);
  });

  it("reads the genre and the latest topic", () => {
    expect(genreOf(SCOPE)).toBe("survey");
    expect(genreOf("# Scope\n")).toBeNull();
    expect(genreOf("# Scope\n\n## Covers\n\n- genre: of the plant floor\n")).toBeNull();
    expect(topicOf(STEERING)).toBe("battery twins");
    expect(topicOf("- Topic: a (2026-12-01)\n- Topic: b c\n")).toBe("b c");
    expect(topicOf("# Steering\n")).toBeNull();
  });

  it("composes the sentence, with the topic only when there is one", () => {
    expect(handRequest("d.md", "survey", "twins")).toBe("Start a Survey in d.md with the survey-writer skill. Topic: twins.");
    expect(handRequest("d.md", "tutorial", null)).toBe("Start a Tutorial in d.md with the tutorial-writer skill.");
    expect(handRequest("d.md", "nothing", null)).toBeNull();
  });
});

describe("the prep strip on the draft page", () => {
  let observer: ReturnType<typeof stubLanding>;
  beforeEach(() => (observer = stubLanding()));

  it("guides a title-only draft, links to its steps, and goes once the draft has prose", async () => {
    const { router, fetcher } = await stepsAt(observer);
    const strip = document.querySelector("[data-prep-strip]")!;
    expect([...strip.querySelectorAll("[data-prep-step]")].map((found) => found.getAttribute("data-done"))).toEqual(["true", "true", "false", "true", "false"]);
    (strip.querySelector('[data-prep-link="outline"]') as HTMLElement).click();
    await landed();
    expect(router.currentRoute.value.query.step).toBe("outline");
    expect(calls(fetcher, "/api/draft/text?")).toBeGreaterThan(0);
  });

  it("stays when the agent writes another draft and goes when it writes this one", async () => {
    await stepsAt(observer);
    const agent = useAgentStore();
    agent.session = { ...SESSION, binding: binding("content/drafts/other.md") };
    await landed();
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
    agent.session = { ...SESSION, binding: binding(SURVEY) };
    await landed();
    expect(document.querySelector("[data-prep-strip]")).toBeNull();
  });

  it("stays away when the draft has prose, or its text cannot be read", async () => {
    await stepsAt(observer, 1440, { text: { draft: SURVEY, text: "# Twins\n\nText.\n", expect: "e".repeat(64) } });
    expect(document.querySelector("[data-prep-strip]")).toBeNull();
    unmountAll();
    await stepsAt(observer, 1440, { text: "offline" });
    expect(document.querySelector("[data-prep-strip]")).toBeNull();
  });

  it("ignores the text of a draft the page has left", async () => {
    const { router, fetcher } = await stepsAt(observer);
    const answered = fetcher.getMockImplementation()!;
    let release: (value: unknown) => void = () => undefined;
    fetcher.mockImplementationOnce(() => new Promise((done) => (release = done)));
    await router.push("/drafts/dt-overview/other");
    await landed();
    fetcher.mockImplementation(answered);
    await router.push("/drafts/dt-overview/survey");
    await landed();
    release({ ok: true, status: 200, json: () => Promise.resolve({ draft: SURVEY, text: "# Other\n\nProse.\n", expect: "e".repeat(64) }) });
    await landed();
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
  });

  it("ignores a failure to read the text of a draft the page has left", async () => {
    const { router, fetcher } = await stepsAt(observer);
    const answered = fetcher.getMockImplementation()!;
    let fail: (reason: unknown) => void = () => undefined;
    fetcher.mockImplementationOnce(() => new Promise((_done, reject) => (fail = reject)));
    await router.push("/drafts/dt-overview/other");
    await landed();
    fetcher.mockImplementation(answered);
    await router.push("/drafts/dt-overview/survey");
    await landed();
    fail(new TypeError("offline"));
    await landed();
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
  });
});
