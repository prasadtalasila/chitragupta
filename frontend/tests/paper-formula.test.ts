import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperPassage } from "@/api/generated/api/paper";
import { typeset } from "@/paper/typeset";
import { useSearchStore } from "@/stores/search";

import { unmountAll } from "./helpers";
import { articles, OVERVIEW, outlineStub, PAPERS, pickButtons, reader, settle, stubPage } from "./paper-dom";

const FRACTION = "\\frac { d x } { d t } = u";
const MISREAD = "\\left( x";

function passages(...found: [string, string][]): PaperPassage[] {
  return found.map(([label, text]) => ({ page: 1, label, text, quotable: true }));
}

async function shown(found: PaperPassage[], outline = outlineStub()) {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ ...PAPERS[OVERVIEW], passages: found }) })));
  const mounted = await reader(OVERVIEW, outline);
  await vi.dynamicImportSettled();
  await settle();
  return mounted;
}

beforeEach(stubPage);

afterEach(unmountAll);

describe("typeset", () => {
  it("typesets an equation, and one whose alignment marks lost their environment", () => {
    expect(typeset(FRACTION)).toContain("<mfrac>");
    expect(typeset("a & = b \\\\ c & = d")).toContain("<mtable");
  });

  it("gives nothing for an equation the parser misread", () => {
    expect(typeset(MISREAD)).toBeNull();
  });

  it("writes no style attribute, link or raw markup, and warns of nothing", () => {
    const warned = vi.spyOn(console, "warn").mockImplementation(() => {});
    expect(typeset("\\color{red} x \\\\ y")).not.toMatch(/\sstyle=/);
    expect(typeset("\\href{javascript:alert(1)}{x}") ?? "").not.toContain("href=");
    expect(typeset("\\text{<img src=x>}")).not.toContain("<img");
    expect(warned).not.toHaveBeenCalled();
  });
});

describe("an equation in the reader", () => {
  it("is typeset, and one KaTeX refuses shows its LaTeX", async () => {
    await shown(passages(["formula", FRACTION], ["formula", MISREAD]));
    expect(articles()[0]?.querySelector("math mfrac")).not.toBeNull();
    expect(articles()[1]?.querySelector("math")).toBeNull();
    expect(articles()[1]?.textContent).toContain(MISREAD);
  });

  it("shows its LaTeX while it holds a search match, so the match can be marked", async () => {
    await shown(passages(["formula", FRACTION]));
    const search = useSearchStore();
    search.payload = { terms: ["frac"], results: [] } as never;
    await settle();
    expect(articles()[0]?.querySelector("mark")?.textContent).toBe("frac");
    expect(articles()[0]?.querySelector("math")).toBeNull();
    search.payload = null;
    await settle();
    expect(articles()[0]?.querySelector("math")).not.toBeNull();
  });

  it("leaves every other passage as plain text", async () => {
    await shown(passages(["text", "costs $x$ and \\frac{1}{2}"]));
    expect(articles()[0]?.querySelector("math")).toBeNull();
    expect(articles()[0]?.textContent).toContain("costs $x$ and \\frac{1}{2}");
  });

  it("is picked as its LaTeX", async () => {
    const outline = outlineStub();
    await shown(passages(["formula", FRACTION]), outline);
    articles()[0]?.click();
    await settle();
    await vi.dynamicImportSettled();
    await settle();
    pickButtons()[0]?.click();
    expect(outline.pick).toHaveBeenCalledWith(OVERVIEW, 0, FRACTION);
  });
});
