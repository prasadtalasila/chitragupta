import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperPayload } from "@/api/generated/api/paper";
import { useConnectionStore } from "@/stores/connection";

import { unmountAll } from "./helpers";
import { articles, FACTORY, INTEROP, OVERVIEW, PAPERS, reader, served, settle, stubPage, SYNC, text } from "./paper-dom";

beforeEach(stubPage);

afterEach(unmountAll);

describe("the reader's states", () => {
  it("is loading, with the key in the header and the list busy, while the request is out", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await reader();
    expect(text()).toContain("Loading the paper…");
    expect(document.querySelector("h3")?.textContent).toBe(OVERVIEW);
    expect(document.querySelector('[aria-busy="true"]')).not.toBeNull();
  });

  it("shows a Docling paper's passages, labelled with their page and label, and its count", async () => {
    const { loaded } = await reader();
    expect(document.querySelector("h3")?.textContent).toBe(PAPERS[OVERVIEW]?.title);
    expect(text()).toContain(`${OVERVIEW} · docling · 3 passages`);
    expect(document.querySelector('[role="feed"]')?.getAttribute("aria-label")).toBe(`Passages of ${OVERVIEW}`);
    expect(articles().map((a) => a.getAttribute("aria-label"))).toEqual([
      "Passage 1 of 3, page 1",
      "Passage 2 of 3, page 1",
      "Passage 3 of 3, page 2",
    ]);
    expect(articles().map((a) => [a.getAttribute("aria-posinset"), a.getAttribute("aria-setsize")])).toEqual([
      ["1", "3"],
      ["2", "3"],
      ["3", "3"],
    ]);
    expect(articles()[0]?.textContent).toContain("Page 1 · Heading");
    expect(articles()[2]?.querySelector("p:last-child")?.textContent).toBe("| kind | scope |\n| - | - |\n| model | asset |");
    expect(document.querySelector('[aria-busy="true"]')).toBeNull();
    expect(loaded).toHaveBeenCalledWith(PAPERS[OVERVIEW]);
  });

  it("names a paper read page by page by its pages, says each is not quotable, and titles it by its key", async () => {
    await reader(FACTORY);
    expect(document.querySelector("h3")?.textContent).toBe(FACTORY);
    expect(text()).toContain(`${FACTORY} · pages · 3 pages`);
    expect(articles()[1]?.getAttribute("aria-label")).toBe("Page 2 of 3");
    expect(articles()[1]?.textContent).toContain("Page 2 · Whole page; not quotable");
  });

  it("is empty, with the ladder's reason, for a paper with no passages", async () => {
    await reader(INTEROP);
    expect(text()).toContain(`No passages to show for ${INTEROP}.`);
    expect(text()).toContain("status is parse_failed -- no current parsed text");
    expect(document.querySelector('[role="feed"]')).toBeNull();
  });

  it("shows the core's words for a refusal, and tries again", async () => {
    await reader(SYNC);
    expect(document.querySelector('[role="status"]')?.textContent).toContain(`${SYNC} is not in the corpus`);
    PAPERS[SYNC] = { ...(PAPERS[OVERVIEW] as PaperPayload), citekey: SYNC };
    try {
      [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "Try again")?.click();
      await settle();
      expect(text()).toContain(`${SYNC} · docling · 3 passages`);
    } finally {
      delete PAPERS[SYNC];
    }
  });

  it.each([
    [{ ok: true, status: 200, body: { citekey: OVERVIEW } }, "The server sent a paper this page cannot read."],
    [{ ok: false, status: 422, body: { detail: [{ msg: "too long" }] } }, "The paper could not load (422: too long)."],
  ])("shows an error for %j", async (reply, message) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ...reply, json: () => Promise.resolve(reply.body) }));
    await reader();
    expect(document.querySelector('[role="status"]')?.textContent).toContain(message);
  });

  it("cannot load while the server is not answering, and asks again when it answers", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await reader();
    expect(text()).toContain("The paper cannot load while the server is not answering.");
    vi.stubGlobal("fetch", vi.fn(served));
    useConnectionStore().link = "offline";
    await settle();
    expect(fetch).not.toHaveBeenCalled();
    useConnectionStore().link = "connected";
    await settle();
    expect(text()).toContain(`${OVERVIEW} · docling · 3 passages`);
  });

  it("keeps a loaded paper's text while the server is not answering, and says so", async () => {
    await reader();
    useConnectionStore().link = "offline";
    await settle();
    expect(text()).toContain("The server is not answering; this text was loaded earlier.");
    expect(articles()).toHaveLength(3);
    useConnectionStore().link = "connected";
    await settle();
    expect(text()).not.toContain("loaded earlier");
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => String(path).startsWith("/api/paper?"))).toHaveLength(1);
  });
});

