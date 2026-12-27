import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as outputsApi from "@/api/outputs";
import type { Ask } from "@/api/topics";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { answer, at, choose, field, fields, links, on, one, PAGE, plain, said, type } from "./ask-dom";
import { expectFolded, unmountAll } from "./helpers";
import { button, click, heading, pageAt, prepare, settled } from "./topics-dom";
import { ANOMALY, DATA, FACTORY, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

describe("the page", () => {
  it("stands under Topics, offers six questions and shows only the fields each needs", async () => {
    await pageAt(PAGE);
    expect(heading()).toBe("Ask about topics");
    expect(one('[data-group="topics"] [aria-current="page"] [data-view-label]').textContent).toBe("Ask about topics");
    expect([...one("#ask-question").querySelectorAll("option")].map((option) => option.textContent)).toEqual([
      "Which papers are about a subject?",
      "What topics is a paper in?",
      "What lies around a topic?",
      "What do two topics share?",
      "How are two topics connected?",
      "Why are two topics not linked?",
    ]);
    const shown: Record<string, string[]> = {};
    for (const question of ["subject", "paper", "around", "share", "connect", "why"]) {
      await choose(question);
      shown[question] = fields();
    }
    expect(shown).toEqual({ subject: ["about"], paper: ["paper"], around: ["a"], share: ["a", "b"], connect: ["a", "b"], why: ["a", "b"] });
    expect(document.querySelector('[data-pane="view"] [data-run]')).toBeNull();
  });

  it.each([
    ["ask=subject", "Type a subject to see its papers."],
    ["ask=paper", "Choose a paper to see its topics."],
    ["ask=around", "Choose a topic to see what lies around it."],
    ["ask=share", "Choose two topics to see what they share."],
    ["ask=share&a=digital twin", "Choose the second topic to see what they share."],
    ["ask=connect&b=digital twin", "Choose the first topic to see how they are connected."],
    ["ask=why&a=digital twin&b=digital twin", "Choose two different topics."],
    ["ask=nonsense", "Type a subject to see its papers."],
    ["ask=share&a=digital twin&a=anomaly detection", "Choose the second topic to see what they share."],
  ])("says what %s still lacks, and asks nothing", async (query, words) => {
    const { fetched } = await pageAt(on(query));
    expect(said()).toBe(words);
    expect(fetched.asks).toEqual([]);
  });

  it("asks once a field is complete, never per letter, and keeps the question in the address", async () => {
    const { fetched, router } = await pageAt(on("ask=share"));
    await type("a", "digital", "input");
    expect(fetched.asks).toEqual([]);
    await type("a", TWIN, "input");
    await type("b", ANOMALY.toUpperCase());
    expect(fetched.asks).toEqual([{ compare: [TWIN, ANOMALY], origins: undefined }]);
    expect(at(router)).toBe(on(`ask=share&a=${TWIN}&b=${ANOMALY}`).replaceAll(" ", "+"));
    await type("b", "");
    expect(said()).toBe("Choose the second topic to see what they share.");
    expectFolded();
  });

  it("refuses a name no topic has, and clears that on the next letter", async () => {
    const { fetched } = await pageAt(on("ask=around"));
    await type("a", "twins", "enter");
    expect(one("[data-field-problem]").textContent).toBe("No topic here is called “twins”. Choose one from the list.");
    expect(field("a").getAttribute("aria-invalid")).toBe("true");
    expect(fetched.asks).toEqual([]);
    await type("a", "twi", "input");
    expect(document.querySelector("[data-field-problem]")).toBeNull();
  });

  it("follows the address when it changes under the page", async () => {
    const { router } = await pageAt(on(`ask=around&a=${TWIN}`));
    await router.push(on(`ask=around&a=${ANOMALY}`));
    await settled();
    expect(field("a").value).toBe(ANOMALY);
  });
});

describe("which papers are about a subject", () => {
  it("lists a topic's papers by title and shows the topic in the graph", async () => {
    const { fetched, router } = await pageAt(on("ask=subject"));
    useLedgerTitlesStore().titles = { [FACTORY]: "A Digital Twin on the Factory Floor" };
    await type("about", TWIN, "enter");
    expect(fetched.asks).toEqual([{ phrase: TWIN, k: "5", origins: undefined }]);
    expect(answer().querySelector("h2")!.textContent).toBe("digital twin has 5 papers");
    expect(said()).toContain("A Digital Twin on the Factory Floor");
    expect(links()).toContain(`#/paper/${FACTORY}`);
    expect(document.querySelector("[data-read-as]")).toBeNull();
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("/corpus/topics/graph?sel=digital+twin");
  });

  it("says which topic a phrase was read as, with the core's note", async () => {
    const found = { ...DATA.topic[ANOMALY]!, resolved_via: "hybrid", note: "semantic resolution unavailable" };
    await pageAt(on("ask=subject&about=faults"), 1440, () => {
      const server = plain();
      server.asked.mockResolvedValue(found as never);
      return server;
    });
    expect(one("[data-read-as]").textContent).toBe("“faults” was read as the topic anomaly detection.");
    expect(said()).toContain("semantic resolution unavailable");
  });

  it("lists what paper search found when no topic matches, and shows more", async () => {
    const hit = (citekey: string, title: string | null) => ({ citekey, title, score: 1, snippet: "", topics: [] });
    const search = (count: number) => ({ ...DATA.paper, view: "search", resolved_via: "search", query: "grid", note: "a note", results: Array.from({ length: count }, (_, index) => hit(`k${index}`, index ? null : "First")) });
    const { fetched } = await pageAt(on("ask=subject&about=grid"), 1440, () => {
      const server = plain();
      server.asked.mockImplementation((ask: Ask) => Promise.resolve(search(ask.k === "5" ? 5 : 7) as never));
      return server;
    });
    expect(answer().querySelector("h2")!.textContent).toBe("No topic matches “grid”. A search of your papers found:");
    expect(said()).toContain("a note");
    expect(answer().querySelectorAll("li")).toHaveLength(5);
    expect(said()).toContain("First");
    expect(document.querySelector("[data-in-graph]")).toBeNull();
    await click(button("Show more", answer()));
    expect(fetched.asked).toHaveBeenLastCalledWith({ phrase: "grid", k: "10", origins: undefined });
    expect(answer().querySelectorAll("li")).toHaveLength(7);
    expect(button("Show more", answer())).toBeUndefined();
  });

  it("saves the overview as Markdown and offers the file", async () => {
    const post = vi.spyOn(outputsApi, "postWrite").mockResolvedValue({ out_error: null } as never);
    await pageAt(on(`ask=subject&about=${TWIN}&origins=seed`));
    await click(button("Save as Markdown", answer()));
    expect(post).toHaveBeenCalledWith(expect.objectContaining({ path: "/api/corpus/discover/out" }), { phrase: [TWIN], out: "content/rendered/topic-overview-digital-twin.md", origins: "seed" });
    expect(one("[data-file]").getAttribute("data-file")).toBe("content/rendered/topic-overview-digital-twin.md");
    post.mockResolvedValue({ out_error: "Could not write the overview" } as never);
    await click(button("Save as Markdown", answer()));
    expect(document.querySelector("[data-file]")).toBeNull();
    expect(one("[data-save-problem]").textContent).toBe("Could not write the overview");
    post.mockRejectedValue(new Refusal("no answer"));
    await click(button("Save as Markdown", answer()));
    expect(one("[data-save-problem]").textContent).toBe("The server is not answering.");
  });
});
