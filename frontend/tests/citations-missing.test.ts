import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";

import { button, citationsAt, click, DATA, HOLM, prepare, refusal, REVIEWS, rows, serve, settled, view } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

function heading(): string {
  return document.querySelector("[data-screen-heading]")?.textContent ?? "";
}

const parts = '[data-citation-table], [data-popup-view], [data-citation-details], canvas, input, [role="tab"]';

function unbarred(): string {
  const copy = view().cloneNode(true) as HTMLElement;
  copy.querySelector("[data-view-bar]")?.remove();
  return copy.textContent!;
}

describe("a project without the network file", () => {
  it.each(["table", "graph"])("draws the core's message on %s, with the path and the command, after one request", async (name) => {
    const server = serve(() => Promise.resolve(DATA.absent));
    await citationsAt(`/corpus/citations/${name}?filter=${REVIEWS}&sel=${HOLM}`);
    expect(heading()).toBe("Citations");
    expect(view().querySelector("h3")?.textContent).toBe("No citation network yet.");
    expect(view().querySelector("code")?.textContent).toBe(DATA.absent.path);
    expect(view().querySelector("pre")?.textContent).toBe(DATA.absent.build);
    expect(unbarred().replace("Check again", "").replace(/\s+/g, "")).toBe(DATA.absent.message.replace(/\s+/g, ""));
    expect([...view().querySelectorAll("button")].map((found) => found.textContent?.trim())).toEqual(["Check again"]);
    expect(view().querySelectorAll(parts)).toHaveLength(0);
    expect(server.network).toHaveBeenCalledTimes(1);
    expect(server.paper).not.toHaveBeenCalled();
  });

  it("asks once more on Check again, and shows the network if it has arrived", async () => {
    const server = serve(() => Promise.resolve(DATA.absent));
    await citationsAt();
    await click(button("Check again"));
    expect(server.network).toHaveBeenCalledTimes(2);
    expect(view().querySelector("pre")).not.toBeNull();
    server.network.mockResolvedValue(DATA.whole);
    await click(button("Check again"));
    expect(server.network).toHaveBeenCalledTimes(3);
    expect(view().querySelector("pre")).toBeNull();
    expect(rows()).toHaveLength(11);
  });
});

describe("a network that could not be read", () => {
  it("says it is loading, then only the core's reason with Try again, then that the server is silent", async () => {
    let fail: (error: Error) => void = () => {};
    const server = serve(() => new Promise((_, reject) => (fail = reject)));
    await citationsAt();
    expect(view().textContent).toContain("Loading the citation network");
    fail(refusal("citation_network", "papers/citation-network.gexf is not valid XML."));
    await settled();
    expect(unbarred().trim()).toBe("papers/citation-network.gexf is not valid XML.Try again");
    expect(view().querySelectorAll(parts)).toHaveLength(0);
    await click(button("Try again"));
    fail(new Refusal("no answer"));
    await settled();
    expect(view().textContent).toContain("server is not answering");
    server.network.mockResolvedValue(DATA.whole);
    await click(button("Try again"));
    expect(rows()).toHaveLength(11);
  });
});
