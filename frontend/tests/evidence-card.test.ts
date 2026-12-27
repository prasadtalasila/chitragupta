import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as outputs from "@/api/outputs";
import * as files from "@/outputs/files";
import { useShellStore } from "@/stores/shell";

import { bodies, find, heldWrites, leave, page, press, renderPage, settled, words } from "./render-dom";
import { evidence, evidenceFile, missing, rendered } from "./rendered-data";
import { DRAFT, EVIDENCE } from "./steps-data";

vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn(() => Promise.resolve(new Blob(["# Evidence"]))) }));
vi.mock("@/outputs/files", async (original) => ({ ...(await original<typeof import("@/outputs/files")>()), save: vi.fn(), open: vi.fn() }));

const CARD = "[data-evidence]";
const NONE = "Nothing is quoted yet from the papers this draft cites.";
const OLD = "Out of date: the draft, its kept evidence or its sections changed after this file was made.";
const made = (stale = false) => evidence({ said: stale ? OLD : null, files: [evidenceFile("pdf", { stale }), evidenceFile("md", { stale }), missing("tex"), evidenceFile("docx", { stale })] });
const shown = (found = evidence()) => renderPage(rendered({ evidence: found }));

beforeEach(() => {
  vi.mocked(outputs.postWrite).mockResolvedValue(EVIDENCE);
});

afterEach(() => {
  leave();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("Evidence for reviewers", () => {
  it("says what the evidence file is, who it is for and not to publish it", async () => {
    await shown();
    expect(words(CARD)).toContain(
      "Lists each cited paper you kept exact words from, with those words. Give it to a supervisor or examiner who wants to check your sources. It holds copyrighted wording, so do not publish it.",
    );
    expect(words("[data-evidence-count]")).toBe("5 papers, 6 quotes");
    expect(words("[data-evidence-make]")).toBe("Make it ▾");
    expect(find(CARD).tagName).toBe("SECTION");
  });

  it("counts one of each in the singular", async () => {
    await shown(evidence({ papers: 1, quotes: 1 }));
    expect(words("[data-evidence-count]")).toBe("1 paper, 1 quote");
  });

  it("makes, views and downloads the evidence file", async () => {
    const { store, refresh } = await shown();
    refresh.mockImplementation(async () => {
      store.drafts[DRAFT]!.files = rendered({ evidence: made() });
    });
    const release = heldWrites();
    await press("[data-evidence-make]");
    expect([...document.querySelectorAll("[data-choice]")].map((found) => found.textContent!.trim())).toEqual(["PDF", "Markdown", "LaTeX", "Word"]);
    await press('[data-choice="pdf"]');
    expect(words("[data-evidence-make]")).toBe("Making it…");
    expect(find("[data-evidence-make]").getAttribute("aria-disabled")).toBe("true");
    await press("[data-evidence-make]");
    expect(document.querySelector("[data-choice]")).toBeNull();
    await release(EVIDENCE);
    expect(bodies()).toEqual([{ draft: DRAFT, output_format: "pdf" }]);
    expect(useShellStore().said).toBe("Done: Evidence for reviewers, PDF");
    expect(words("[data-evidence-make]")).toBe("Make it again ▾");
    expect(document.activeElement).toBe(find("[data-evidence-make]"));
    expect([...document.querySelectorAll(`${CARD} [data-evidence-file]`)].map((found) => found.getAttribute("data-evidence-file"))).toEqual(["pdf", "md", "docx"]);
    expect(document.querySelector('[aria-label="View survey.evidence.docx"]')).toBeNull();
    await press('[aria-label="View survey.evidence.md"]');
    await vi.waitFor(() => expect(words("[data-output-viewer] h1")).toBe("Evidence"));
    expect(outputs.getOutput).toHaveBeenLastCalledWith("content/rendered/dt-overview/survey.evidence.md");
    expect(find('[aria-label="View survey.evidence.md"]').getAttribute("aria-pressed")).toBe("true");
    await press(`${CARD} [aria-label="Download survey.evidence.pdf"]`);
    expect(files.save).toHaveBeenCalledWith(expect.any(Blob), "survey.evidence.pdf", document, URL);
  });

  it("says when the file is older than what it is made from", async () => {
    await shown(made(true));
    expect(words("[data-evidence-old]")).toBe(OLD);
    leave();
    await shown(made());
    expect(document.querySelector("[data-evidence-old]")).toBeNull();
  });

  it("clears what it last said before it makes another, so the same words are heard again", async () => {
    await shown(made());
    useShellStore().said = "Done: Evidence for reviewers, PDF";
    const release = heldWrites();
    await press("[data-evidence-make]");
    await press('[data-choice="pdf"]');
    expect(useShellStore().said).toBe("");
    await release(EVIDENCE);
    expect(useShellStore().said).toBe("Done: Evidence for reviewers, PDF");
  });

  it("says nothing is quoted, not done, when the last quote went before it was made", async () => {
    const { store, refresh } = await shown();
    refresh.mockImplementation(async () => {
      store.drafts[DRAFT]!.files = rendered({ evidence: evidence({ papers: 0, quotes: 0, said: NONE }) });
    });
    vi.mocked(outputs.postWrite).mockResolvedValue({ ...EVIDENCE, path: null, said: "Nothing is quoted yet, so no evidence file was made." } as unknown as typeof EVIDENCE);
    await press("[data-evidence-make]");
    await press('[data-choice="pdf"]');
    expect(words("[data-evidence-none]")).toContain("Nothing is quoted yet");
    expect(useShellStore().said).toBe("Nothing is quoted yet, so no evidence file was made.");
  });

  it("says why its files could not be read, offers those there are, and leaves the page working", async () => {
    await shown(evidence({ ...made(), papers: 0, quotes: 0, problem: "evidence.md is not UTF-8 text." }));
    expect(words("[data-evidence-problem]")).toBe("evidence.md is not UTF-8 text.");
    expect(document.querySelector("[data-evidence-none], [data-evidence-make], [data-evidence-count]")).toBeNull();
    expect(find('[aria-label="Download survey.evidence.pdf"]')).toBeTruthy();
    await press('[aria-label="View survey.md"]');
    expect(find("[data-output-viewer]")).toBeTruthy();
  });

  it("keeps why it could not be made until the next try, also when the page is left", async () => {
    vi.mocked(outputs.postWrite).mockRejectedValue(new Refusal("refused", "pandoc failed", { reason: "refused", message: "pandoc failed: no LuaLaTeX", exit_code: 1 }));
    await shown();
    await press("[data-evidence-make]");
    await press('[data-choice="pdf"]');
    expect(words(`${CARD} [role=alert]`)).toBe("pandoc failed: no LuaLaTeX");
    leave();
    page();
    await settled();
    expect(words(`${CARD} [role=alert]`)).toBe("pandoc failed: no LuaLaTeX");
    vi.mocked(outputs.postWrite).mockResolvedValue(EVIDENCE);
    await press("[data-evidence-make]");
    await press('[data-choice="md"]');
    expect(document.querySelector(`${CARD} [role=alert]`)).toBeNull();
  });

  it("says nothing is quoted yet, and where to add a quote, with no button to press", async () => {
    await shown(evidence({ papers: 0, quotes: 0, said: NONE, files: made().files }));
    expect(words(CARD)).toContain("Nothing is quoted yet from the papers this draft cites. Ask the agent to add the exact words it relied on to evidence.md, as quote: lines. You can read that file in Working notes › Evidence.");
    expect(document.querySelectorAll(`${CARD} button`)).toHaveLength(0);
    expect(words(`${CARD} a`)).toBe("Working notes › Evidence");
    expect(find(`${CARD} a`).getAttribute("href")).toBe("/drafts/dt-overview/survey?step=working-notes&tab=evidence");
  });

  it("is folded for a genre whose skill makes none, and still works", async () => {
    await shown(evidence({ genre_emits: false }));
    expect(find(CARD).tagName).toBe("DETAILS");
    expect((find(CARD) as HTMLDetailsElement).open).toBe(false);
    expect(words(`${CARD} summary`)).toBe("Evidence for reviewers · not usual for this kind of draft");
    await press("[data-evidence-make]");
    await press('[data-choice="tex"]');
    expect(bodies()).toEqual([{ draft: DRAFT, output_format: "tex" }]);
  });
});
