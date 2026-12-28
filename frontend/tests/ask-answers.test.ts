import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { Ask } from "@/api/topics";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { answer, at, field, links, on, one, PAGE, pair, plain, said, type } from "./ask-dom";
import { unmountAll } from "./helpers";
import { button, click, pageAt, prepare, settled } from "./topics-dom";
import { ANOMALY, ANOMALY_PAPER, answerFor, DATA, FACTORY, GRAPH, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);
afterEach(() => unmountAll());

describe("what topics a paper is in", () => {
  it("takes a title for its citekey and leads on to each topic", async () => {
    const { fetched, router } = await pageAt(on("ask=paper"));
    useLedgerTitlesStore().titles = { [FACTORY]: "A Digital Twin on the Factory Floor" };
    await settled();
    await type("paper", "a digital twin on the factory floor");
    expect(fetched.asks).toEqual([{ paper: FACTORY, origins: undefined }]);
    expect(field("paper").value).toBe(FACTORY);
    expect(answer().querySelector("h2")!.textContent).toBe("A Digital Twin on the Factory Floor is in 4 topics");
    await click([...answer().querySelectorAll("a")].find((link) => link.textContent === TWIN)!);
    expect(at(router)).toBe("/corpus/discover?ask=subject&about=digital+twin");
  });

  it("asks for a citekey as typed while the corpus list is missing", async () => {
    const { fetched } = await pageAt(on("ask=paper"));
    await type("paper", FACTORY);
    expect(fetched.asks).toEqual([{ paper: FACTORY, origins: undefined }]);
    expect(answer().querySelector("h2")!.textContent).toBe(`${FACTORY} is in 4 topics`);
  });
});

describe("what lies around a topic", () => {
  it("lists the rings, asks again at another reach, and shows the topic pinned", async () => {
    const { fetched, router } = await pageAt(on(`ask=around&a=${TWIN}`));
    expect(fetched.asks).toEqual([{ phrase: TWIN, hops: "1", origins: undefined }]);
    expect(answer().querySelector("h2")!.textContent).toBe("Around digital twin");
    expect(answer().querySelector("h3")!.textContent).toBe("1 step away");
    await click(button("Everything linked"));
    expect(fetched.asks.at(-1)).toEqual({ phrase: TWIN, hops: "all", origins: undefined });
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("/corpus/topics/graph?pin=digital+twin&hops=all");
  });

  it.each([
    [[], 0, "No topic is linked to this one."],
    [[{ hop: 1, topics: [{ label: ANOMALY }] }, { hop: 2, topics: [{ label: STANDARDS }] }], 1, "2 steps away"],
    [[{ hop: 1, topics: [{ label: ANOMALY }] }], 1, "1 topic is further away or not linked."],
    [[{ hop: 1, topics: [{ label: ANOMALY }] }], 3, "3 topics are further away or not linked."],
  ])("says it of rings %j with %i left", async (rings, unreached, words) => {
    await pageAt(on(`ask=around&a=${TWIN}&hops=2`), 1440, () => {
      const server = plain();
      server.asked.mockResolvedValue({ ...DATA.hops[TWIN]!, rings, unreached } as never);
      return server;
    });
    expect(said()).toContain(words);
  });
});

describe("two topics", () => {
  it("lists what they share and pins both in the graph", async () => {
    const { router } = await pageAt(on(`ask=share&${pair(TWIN, ANOMALY)}`));
    expect(answer().querySelector("h2")!.textContent).toBe("digital twin and anomaly detection share 2 papers");
    expect(links()).toEqual(expect.arrayContaining([`#/paper/${FACTORY}`, `#/paper/${ANOMALY_PAPER}`]));
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("/corpus/topics/graph?pin=digital+twin&pin=anomaly+detection");
  });

  it.each([
    [[], "share no paper"],
    [[FACTORY], "share 1 paper"],
  ])("says so when they share %j", async (shared, words) => {
    await pageAt(on(`ask=share&${pair(TWIN, ANOMALY)}`), 1440, () => {
      const server = plain();
      server.asked.mockResolvedValue({ ...DATA.compare, pairs: [{ a: TWIN, b: ANOMALY, shared }] } as never);
      return server;
    });
    expect(answer().querySelector("h2")!.textContent).toBe(`digital twin and anomaly detection ${words}`);
  });

  it("walks between them by shared papers or by meaning", async () => {
    const { fetched, router } = await pageAt(on(`ask=connect&${pair(TWIN, STANDARDS)}`));
    expect(fetched.asks).toEqual([{ path: [TWIN, STANDARDS], family: "overlap" }]);
    expect(document.querySelector("[data-no-path]")).not.toBeNull();
    await click(button("Meaning"));
    expect(fetched.asks.at(-1)).toEqual({ path: [TWIN, STANDARDS], family: "semantic" });
    expect(answer().querySelectorAll("[data-path-hops] li").length).toBeGreaterThan(0);
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("ask=path-semantic");
  });

  it("gives the core's sentence on why they are not linked", async () => {
    const { fetched, router } = await pageAt(on(`ask=why&${pair(TWIN, ANOMALY)}`));
    expect(fetched.asks).toEqual([{ why: [TWIN, ANOMALY], origins: undefined }]);
    expect(one("[data-says]").textContent).toBe((DATA.why as unknown as { says: string }).says);
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("ask=why");
  });
});

describe("the Nodes filter set on Topics", () => {
  it("comes along from Topics and goes back with the person", async () => {
    const { router } = await pageAt("/corpus/topics/table?origins=seed,keyword");
    await click(one('[data-corpus-menu] [data-view-id="discover"]'));
    expect(at(router)).toBe("/corpus/discover?origins=seed,keyword");
    await click(one('[data-corpus-menu] [data-view-id="topics"]'));
    expect(at(router)).toBe("/corpus/topics/table?origins=seed,keyword");
  });

  it("applies to the answer and the suggestions, says so, and can be taken off here", async () => {
    const { fetched, router } = await pageAt(on(`ask=around&a=${TWIN}&origins=seed,keyword,corroborated`));
    expect(one("[data-topics-filter]").textContent).toContain("A filter from Topics is on. emergent topics are left out.");
    expect(fetched.asks).toEqual([{ phrase: TWIN, hops: "1", origins: "seed,keyword,corroborated" }]);
    expect([...one("#ask-a-suggest").querySelectorAll("option")].map((option) => option.value)).not.toContain("topic-0");
    await click(button("Show all topics"));
    expect(at(router)).toBe("/corpus/discover?ask=around&a=digital+twin");
    expect(fetched.asks.at(-1)).toEqual({ phrase: TWIN, hops: "1", origins: undefined });
    expect(document.querySelector("[data-topics-filter]")).toBeNull();
    expect([...one("#ask-a-suggest").querySelectorAll("option")].map((option) => option.value)).toContain("topic-0");
  });

  it("leaves out topics of fewer papers too, says so, and hands the number to the graph", async () => {
    const { fetched, router } = await pageAt(on(`ask=around&a=${TWIN}&papers=3`));
    expect(fetched.loaded).toHaveBeenLastCalledWith(undefined, "3");
    expect(one("[data-topics-filter]").textContent).toContain("A filter from Topics is on. Topics of fewer than 3 papers are left out.");
    expect(fetched.asks).toEqual([{ phrase: TWIN, hops: "1", origins: undefined, min_papers: "3" }]);
    await click(one("[data-in-graph]"));
    expect(at(router)).toContain("papers=3");
  });

  it.each([
    [`ask=around&a=topic-0&origins=seed`, "“topic-0” is not among the topics shown: the filter from Topics may leave it out."],
    [`ask=share&${pair(TWIN, "topic-0")}&origins=seed`, "“topic-0” is not among the topics shown: the filter from Topics may leave it out."],
    [`ask=why&${pair("twins", TWIN)}`, "“twins” is not a topic."],
  ])("asks nothing about a topic that is not there, which the core would read as the nearest one: %s", async (query, words) => {
    const { fetched } = await pageAt(on(query));
    expect(said()).toBe(words);
    expect(fetched.asks).toEqual([]);
  });

  it("marks a step through a topic it leaves out, since a path is walked over every topic", async () => {
    const through = { ...DATA.pathSemantic, hops: [{ a: TWIN, b: "topic-0", family: "semantic", strength: 0.7, index: 0, evidence: [] }] };
    await pageAt(on(`ask=connect&by=semantic&${pair(TWIN, STANDARDS)}&origins=seed`), 1440, () => {
      const server = plain();
      const graph = GRAPH;
      server.loaded.mockResolvedValue({ ...graph, topics: graph.topics.filter((topic) => topic.origin === "seed") });
      server.asked.mockResolvedValue(through as never);
      return server;
    });
    expect(document.querySelectorAll("[data-outside]")).toHaveLength(1);
  });
});

describe("answers that come late or not at all", () => {
  it("never lets a slow answer replace a newer one", async () => {
    const slow: ((found: unknown) => void)[] = [];
    await pageAt(on(`ask=subject&about=${TWIN}`), 1440, () => {
      const server = plain();
      server.asked.mockImplementation((ask: Ask) => (ask.phrase === TWIN ? new Promise((done) => slow.push(done as never)) : Promise.resolve(answerFor(ask))));
      return server;
    });
    expect(said()).toBe("Looking…");
    await type("about", ANOMALY);
    expect(answer().querySelector("h2")!.textContent).toContain(ANOMALY);
    slow[0]!(DATA.topic[TWIN]);
    await settled();
    expect(answer().querySelector("h2")!.textContent).toContain(ANOMALY);
  });

  it("says why there is no answer and tries again", async () => {
    const { fetched } = await pageAt(on(`ask=subject&about=${TWIN}`), 1440, () => {
      const server = plain();
      server.asked.mockRejectedValueOnce(new Refusal("no answer"));
      return server;
    });
    expect(said()).toContain("The server is not answering.");
    await click(button("Try again", answer()));
    expect(fetched.asked).toHaveBeenCalledTimes(2);
    expect(answer().querySelector("h2")!.textContent).toBe("digital twin has 5 papers");
  });

  it("asks nothing before the topics are there, and tries them again", async () => {
    const { fetched } = await pageAt(on(`ask=subject&about=${TWIN}`), 1440, () => {
      const server = plain();
      server.loaded.mockRejectedValueOnce(new Refusal("no answer"));
      return server;
    });
    expect(document.querySelector("#ask-question")).toBeNull();
    expect(fetched.asks).toEqual([]);
    await click(button("Try again"));
    expect(document.querySelector("#ask-question")).not.toBeNull();
    expect(fetched.asks).toHaveLength(1);
  });

  it("says it is loading the topics", async () => {
    await pageAt(PAGE, 1440, () => {
      const server = plain();
      server.loaded.mockReturnValue(new Promise(() => {}));
      return server;
    });
    expect(one('[data-pane="view"]').textContent).toContain("Loading the topics…");
  });
});

describe("a paper in an answer", () => {
  it("opens over the page and goes back to the answer", async () => {
    const { router } = await pageAt(on(`ask=share&${pair(TWIN, ANOMALY)}`));
    await click(answer().querySelector("a")!);
    expect(at(router)).toContain(`read=${FACTORY}`);
    expect(document.querySelector("[data-detail-popup]")).not.toBeNull();
    await click(one('[data-detail-popup] [aria-label="Close"]'));
    await vi.waitFor(() => expect(document.querySelector("[data-detail-popup]")).toBeNull());
    expect(answer().querySelector("h2")!.textContent).toContain("share 2 papers");
  });
});
