import { describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import { bodyFor, type Pill, RENDER_ORDER, renderAll } from "@/outputs/renderAll";

const BODY = { input_path: "content/drafts/dt-overview/survey.md", fragment: true, index_terms: "terms.md", omit_solutions: true, margin: "1in" };

describe("one format's body", () => {
  it("drops the LaTeX-only options from every format but tex, and gives the first the term table to check", () => {
    expect(bodyFor("pdf", BODY)).toEqual({ input_path: BODY.input_path, margin: "1in", output_format: "pdf" });
    expect(bodyFor("md", BODY)).toEqual({ input_path: BODY.input_path, index_terms: "terms.md", margin: "1in", output_format: "md" });
  });

  it("keeps them for tex", () => {
    expect(bodyFor("tex", BODY)).toEqual({ ...BODY, output_format: "tex" });
  });
});

describe("rendering every format", () => {
  it("posts md, tex, pdf and docx in turn, and a refused format does not stop the rest", async () => {
    const post = vi.fn<(format: string, body: Record<string, unknown>) => Promise<unknown>>((format) => (format === "pdf" ? Promise.reject(new Refusal("400", "", { reason: "refused", message: "LuaLaTeX is not installed.", exit_code: 1 })) : Promise.resolve({})));
    const seen: (readonly Pill[])[] = [];
    const pills = await renderAll(BODY, post, (now) => seen.push(now));
    expect(RENDER_ORDER).toEqual(["md", "tex", "pdf", "docx"]);
    expect(post.mock.calls.map(([format]) => format)).toEqual(["md", "tex", "pdf", "docx"]);
    expect(post.mock.calls[2]![1]).toEqual(bodyFor("pdf", BODY));
    expect(pills.map((pill) => pill.state)).toEqual(["done", "done", "failed", "done"]);
    expect(pills[2]!.problem).toBe("LuaLaTeX is not installed.");
    for (const format of RENDER_ORDER) expect(seen.some((now) => now.find((pill) => pill.format === format)?.state === "running")).toBe(true);
    expect(seen[0]!.map((pill) => pill.state)).toEqual(["running", "waiting", "waiting", "waiting"]);
  });

  it("says a server that does not answer as such", async () => {
    const pills = await renderAll(BODY, () => Promise.reject(new Refusal("no answer")), () => {});
    expect(pills.every((pill) => pill.state === "failed" && pill.problem === "The server is not answering.")).toBe(true);
  });
});
