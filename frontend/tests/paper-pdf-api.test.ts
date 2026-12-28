import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { PaperDocument } from "@/api/generated/draft/paper";
import type { PdfPayload } from "@/api/generated/corpus/pdf";
import { getAt, getCited, getPdf, getPdfInfo } from "@/api/paperPdf";

import { OVERVIEW, PAPERS } from "./paper-dom";

const INFO: PdfPayload = { verb: "corpus pdf", command: "c", version: "1", notes: [], citekey: OVERVIEW, path: "/p.pdf", reason: null, changed: false, stamp: "1-1" };
const DOCUMENT = { ...PAPERS[OVERVIEW]!, verb: "draft paper", command: "c", version: "1", notes: [], passages: [], selection: "none" } as PaperDocument;

let asked: URL;
function answer(body: unknown): void {
  vi.stubGlobal("fetch", vi.fn((path: string) => {
    asked = new URL(path, "http://x");
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body), blob: () => Promise.resolve(body) });
  }));
}

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});
afterEach(() => vi.unstubAllGlobals());

describe("the PDF routes", () => {
  it("say where a paper's PDF is, and give its bytes", async () => {
    answer(INFO);
    expect(await getPdfInfo(OVERVIEW)).toEqual(INFO);
    expect([asked.pathname, asked.searchParams.get("citekey")]).toEqual(["/api/corpus/pdf", OVERVIEW]);
    const bytes = new Blob(["%PDF"]);
    answer(bytes);
    expect(await getPdf(OVERVIEW)).toBe(bytes);
    expect(asked.pathname).toBe("/api/paper/pdf");
  });

  it("find the passage at every point of a selection, by the start of its words", async () => {
    answer(DOCUMENT);
    expect(await getAt(OVERVIEW, { page: 2, points: [[60, 570], [61.5, 560]], words: "w".repeat(900) })).toEqual(DOCUMENT);
    expect(asked.pathname).toBe("/api/draft/paper");
    expect(asked.searchParams.getAll("at")).toEqual(["60,570", "61.5,560"]);
    expect([asked.searchParams.get("page"), asked.searchParams.get("words")]).toEqual(["2", "w".repeat(500)]);
  });

  it("find a passage by its digest", async () => {
    answer(DOCUMENT);
    await getCited(OVERVIEW, "0".repeat(64));
    expect(asked.searchParams.get("passage")).toBe("0".repeat(64));
  });
});
