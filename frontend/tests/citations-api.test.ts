import { beforeEach, describe, expect, it, vi } from "vitest";

import { getCitations, getCitationsPaper } from "@/api/citations";
import { adoptToken } from "@/api/client";

import { DATA, HOLM } from "./citations-fixture";

function answering(body: unknown) {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve(body) });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

describe("the citations route", () => {
  it("reads the network, or that there is none, repeating each filter", async () => {
    const fetcher = answering(DATA.whole);
    expect(await getCitations({})).toEqual(DATA.whole);
    expect(fetcher.mock.calls[0]![0]).toBe("/api/corpus/citations");
    await getCitations({ filter: ["a: b & c:1..", "d:e"], find: undefined, desc: "true" });
    expect(fetcher.mock.calls[1]![0]).toBe("/api/corpus/citations?filter=a%3A+b+%26+c%3A1..&filter=d%3Ae&desc=true");
    answering(DATA.absent);
    expect(await getCitations({})).toEqual(DATA.absent);
  });

  it("reads one paper", async () => {
    const fetcher = answering(DATA.paper[HOLM]);
    expect(await getCitationsPaper(HOLM)).toEqual(DATA.paper[HOLM]);
    expect(fetcher.mock.calls[0]![0]).toBe(`/api/corpus/citations?paper=${HOLM}`);
  });

  it("refuses an answer of another view or shape", async () => {
    answering(DATA.paper[HOLM]);
    await expect(getCitations({})).rejects.toThrow("shape: paper");
    answering({ view: "network" });
    await expect(getCitations({})).rejects.toThrow("refused: shape");
  });
});
