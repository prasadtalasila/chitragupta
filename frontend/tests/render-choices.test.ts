import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as outputs from "@/api/outputs";
import { useRenders } from "@/outputs/renders";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { bodies, choose, find, heldWrites, leave, page, press, renderPage, settled, submit, type, words } from "./render-dom";
import { missing, rendered, renderedFile } from "./rendered-data";
import { DRAFT, RENDERED } from "./steps-data";

vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn() }));

const ORDER = ["md", "tex", "pdf", "docx"];
const form = () => document.querySelector("[data-render-form]");
const pills = () => [...document.querySelectorAll("[data-pill]")].map((pill) => `${pill.textContent!.replace(/\s+/g, " ").trim()}`);
const noLua = new Refusal("tool_missing", "LuaLaTeX is not installed.", { reason: "tool_missing", message: "LuaLaTeX is not installed.", exit_code: 1 });
const said = "`csl` resolves outside the project.";
const outside = new Refusal("outside_project", said, { reason: "outside_project", message: said, exit_code: 1 });

beforeEach(() => {
  vi.mocked(outputs.postWrite).mockResolvedValue(RENDERED);
});

afterEach(() => {
  leave();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("Defaults", () => {
  it("renders all four at once, opening no form", async () => {
    const { refresh, steps } = await renderPage();
    refresh.mockClear();
    await choose("defaults");
    expect(form()).toBeNull();
    expect(bodies()).toEqual(ORDER.map((format) => ({ input_path: DRAFT, output_format: format })));
    expect(refresh).toHaveBeenCalledWith(DRAFT);
    expect(steps).toHaveBeenCalledWith(DRAFT);
    expect(useConsoleStore().entries).toHaveLength(4);
    expect(useShellStore().said).toBe("Done: Render");
  });

  it("says in the menu what each choice does", async () => {
    await renderPage();
    expect(words("[data-rerender]")).toBe("Re-render ▾");
    await press("[data-rerender]");
    expect(words('[data-choice="defaults"]')).toBe("Defaults All four files, with the citation style in config.toml and the standard page");
    expect(words('[data-choice="customize"]')).toBe("Customize… Opens the form");
  });

  it("is named Render before the first one", async () => {
    await renderPage(rendered({ files: ["pdf", "md", "tex", "docx"].map(missing) }));
    expect(words("[data-rerender]")).toBe("Render ▾");
  });

  it("offers the same two choices from the out-of-date banner", async () => {
    await renderPage(rendered({ files: [renderedFile("pdf", { stale: true })] }));
    expect(words("[data-render-status]")).toContain("Draft changed since last render.");
    expect(words("[data-rerender]")).toBe("Re-render now ▾");
    await choose("customize");
    expect(form()).not.toBeNull();
    await press("[data-render-cancel]");
    await choose("defaults");
    expect(bodies()).toHaveLength(4);
  });
});

describe("Customize…", () => {
  it("opens the form, and closes it when Render is pressed", async () => {
    await renderPage();
    const release = heldWrites();
    await choose("customize");
    expect(form()!.contains(document.activeElement)).toBe(true);
    await type("margin", "2cm");
    await submit();
    expect(form()).toBeNull();
    expect(document.activeElement).toBe(find("[data-rerender]"));
    for (let left = ORDER.length; left; left -= 1) await release();
    expect(bodies()).toEqual(ORDER.map((format) => ({ input_path: DRAFT, margin: "2cm", output_format: format })));
    await choose("customize");
    expect((find('[data-field="margin"] input') as HTMLInputElement).value).toBe("");
  });

  it("closes on Cancel and gives the focus back", async () => {
    await renderPage();
    await choose("customize");
    await press("[data-render-cancel]");
    expect(form()).toBeNull();
    expect(document.activeElement).toBe(find("[data-rerender]"));
  });

  it("stays open with the problem beside a field that is refused, and renders nothing", async () => {
    await renderPage();
    await choose("customize");
    find('[data-field="omit_solutions"] input').click();
    await submit();
    expect(words('[data-field="omit_solutions"] [role="alert"]')).toContain("needs Fragment");
    expect(bodies()).toEqual([]);
  });

  it("comes back at the field the server refuses at once, with what was typed, and stops there", async () => {
    vi.mocked(outputs.postWrite).mockRejectedValue(outside);
    await renderPage();
    await choose("customize");
    await type("csl", "../mine.csl");
    await submit();
    expect(bodies()).toHaveLength(1);
    expect(words('[data-field="csl"] [role="alert"]')).toBe(said);
    expect((find('[data-field="csl"] input') as HTMLInputElement).value).toBe("../mine.csl");
    expect(document.querySelector("[data-render-failed]")).toBeNull();
    expect(useShellStore().said).toBe("");
    await press("[data-render-cancel]");
    await choose("customize");
    expect(document.querySelector('[data-field="csl"] [role="alert"]')).toBeNull();
    expect((find('[data-field="csl"] input') as HTMLInputElement).value).toBe("../mine.csl");
  });

  it("names a style or a term table that is not there beside its field", async () => {
    const absent = "`index_terms` names no file: t.json.";
    vi.mocked(outputs.postWrite).mockRejectedValue(new Refusal("not_found", absent, { reason: "not_found", message: absent, exit_code: 1 }));
    await renderPage();
    await choose("customize");
    await type("index_terms", "t.json");
    await submit();
    expect(bodies()).toEqual([{ input_path: DRAFT, index_terms: "t.json", output_format: "md" }]);
    expect(words('[data-field="index_terms"] [role="alert"]')).toBe(absent);
  });

  it("keeps the first format's own reason when a later one refuses a field", async () => {
    const gate = new Refusal("refused", "The gate refuses this draft.", { reason: "refused", message: "The gate refuses this draft.", exit_code: 1 });
    vi.mocked(outputs.postWrite).mockImplementation((_view, body) => Promise.reject(body.output_format === "md" ? gate : outside));
    await renderPage();
    await choose("customize");
    await type("csl", "../mine.csl");
    await submit();
    expect(form()).toBeNull();
    expect(bodies()).toHaveLength(4);
    expect(words('[data-failed-format="md"]')).toContain("The gate refuses this draft.");
    expect(words('[data-failed-format="tex"]')).toContain(said);
  });

  it("keeps the last run's reasons when a new one is called off at a field", async () => {
    vi.mocked(outputs.postWrite).mockRejectedValue(noLua);
    await renderPage();
    await choose("defaults");
    vi.mocked(outputs.postWrite).mockRejectedValue(outside);
    await choose("customize");
    await type("csl", "../mine.csl");
    await submit();
    expect(form()).not.toBeNull();
    expect(words('[data-failed-format="md"]')).toContain("LuaLaTeX is not installed.");
  });

  it("goes on past a field only one later format refuses, and says so in the form when it is opened", async () => {
    vi.mocked(outputs.postWrite).mockImplementation((_view, body) => (body.output_format === "tex" ? Promise.reject(new Refusal("422", "index_terms: `../t.json` is outside the project.")) : Promise.resolve(RENDERED)));
    await renderPage();
    await choose("customize");
    await type("index_terms", "../t.json");
    await submit();
    expect(form()).toBeNull();
    expect(bodies()).toHaveLength(4);
    expect(words('[data-failed-format="tex"]')).toContain("outside the project");
    await choose("customize");
    expect(words('[data-field="index_terms"] [role="alert"]')).toContain("outside the project");
  });
});

describe("a render under way", () => {
  it("shows each format's progress on the page, and a failure's reason after the rest finish", async () => {
    await renderPage();
    const release = heldWrites();
    await choose("defaults");
    expect(pills()).toEqual(["… Markdown, running", "LaTeX, waiting", "PDF, waiting", "Word, waiting"]);
    expect(useShellStore().said).toBe("Rendering Markdown");
    expect(words("[data-render-status]")).toBe("");
    expect(find("[data-render-status]").getAttribute("role")).toBeNull();
    await release();
    await release();
    await release(noLua);
    expect(pills()).toEqual(["✓ Markdown, done", "✓ LaTeX, done", "✗ PDF, failed", "… Word, running"]);
    await release();
    expect(pills()).toEqual([]);
    expect(words("[data-render-status]")).toBe("Not every file was rendered.");
    expect(words('[data-failed-format="pdf"]')).toBe("✗ PDF LuaLaTeX is not installed.");
    expect(useShellStore().said).toBe("Render failed: PDF");
    vi.mocked(outputs.postWrite).mockResolvedValue(RENDERED);
    await choose("defaults");
    expect(document.querySelector("[data-failed-format]")).toBeNull();
    expect(words("[data-render-status]")).toContain("Up to date.");
  });

  it("keeps the menu shut and its focus", async () => {
    await renderPage();
    const release = heldWrites();
    await choose("defaults");
    expect(document.activeElement).toBe(find("[data-rerender]"));
    expect(find("[data-rerender]").getAttribute("aria-disabled")).toBe("true");
    await press("[data-rerender]");
    expect(document.querySelector("[data-choice]")).toBeNull();
    for (let left = ORDER.length; left; left -= 1) await release();
    expect(find("[data-rerender]").getAttribute("aria-disabled")).toBeNull();
    expect(bodies()).toHaveLength(4);
  });

  it("goes on when the page is left, and shows where it is on return", async () => {
    await renderPage();
    const release = heldWrites();
    await choose("defaults");
    leave();
    await release();
    page();
    await settled();
    expect(pills().slice(0, 2)).toEqual(["✓ Markdown, done", "… LaTeX, running"]);
    leave();
    await release();
    await release(noLua);
    await release();
    page();
    await settled();
    expect(words('[data-failed-format="pdf"]')).toContain("LuaLaTeX is not installed.");
  });

  it("runs once however often it is asked", async () => {
    await renderPage();
    heldWrites();
    const runs = useRenders();
    void runs.render(DRAFT);
    void runs.render(DRAFT);
    void runs.makeEvidence(DRAFT, "md");
    void runs.makeEvidence(DRAFT, "pdf");
    expect(bodies()).toEqual([
      { input_path: DRAFT, output_format: "md" },
      { draft: DRAFT, output_format: "md" },
    ]);
  });

  it("says the draft changed before it says what failed", async () => {
    vi.mocked(outputs.postWrite).mockRejectedValue(new Refusal("no answer"));
    await renderPage(rendered({ files: [renderedFile("pdf", { stale: true })] }));
    await choose("defaults");
    expect(words("[data-render-status]")).toContain("Draft changed since last render.");
    expect(words("[data-render-failed]")).toContain("The server is not answering.");
    expect(document.querySelectorAll("[data-failed-format]")).toHaveLength(4);
  });
});
