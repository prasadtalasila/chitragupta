import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as commands from "@/api/commands";
import * as outputs from "@/api/outputs";
import * as authored from "@/authored/confirm";
import RunsView from "@/runs/RunsView.vue";
import { isText, labelFor, resolve, sent } from "@/runs/runs";
import { useConsoleStore } from "@/stores/console";
import { CHECK_RUNS, type Run, stepOf } from "@/workspace/catalogue";

import { DRAFT, KEY } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), getView: vi.fn() }));
vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn() }));
vi.mock("@/authored/confirm", () => ({ confirmThen: vi.fn() }));

const FIXED = { draft: DRAFT, drafts: [DRAFT], input_path: DRAFT };
const VERBATIM = CHECK_RUNS.verbatim!;
const SCANNED = { verb: "review verbatim scan", command: "python -m chitragupta.review verbatim scan x --json", written: { md: "/p/content/review/x.verbatim.md", json: "/p/content/review/x.verbatim.json" }, notes: [] };
const mounted: { unmount(): void }[] = [];

async function shown(runs: readonly Run[], fixed: Record<string, string | string[]> = FIXED) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(RunsView, { props: { runs, fixed, title: "Verbatim" }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

function button(wrapper: Awaited<ReturnType<typeof shown>>, words: string) {
  return wrapper.findAll("button").find((found) => found.text() === words)!;
}

async function settled(): Promise<void> {
  await vi.dynamicImportSettled();
  await flushPromises();
}

beforeEach(() => {
  vi.mocked(outputs.postWrite).mockResolvedValue(SCANNED);
  vi.mocked(outputs.getOutput).mockResolvedValue(new Blob(["# Verbatim scan\n"]));
  vi.mocked(commands.getView).mockResolvedValue({ verb: "review verbatim overlap", command: "python -m chitragupta.review verbatim overlap x --json", runs: [] });
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("a step's runs", () => {
  it("draws one button per command, in words, and none for a single command", async () => {
    const wrapper = await shown(VERBATIM);
    expect(wrapper.findAll("[data-run]").map((found) => found.text())).toEqual(["Scan", "File the report", "Text overlap…", "Locate…", "Recheck", "Re-file the verbatim report", "Verbatim cards"]);
    expect(wrapper.find("[data-run-form]").exists()).toBe(false);
    const single = await shown(["GET /api/draft/style"]);
    expect(single.find("[data-run]").exists()).toBe(false);
    expect(single.find("[data-run-form]").attributes("data-for")).toBe("GET /api/draft/style");
    expect(single.find('[data-field="language"] label').text()).toBe("Language");
    expect(single.find('[data-field="drafts"]').exists()).toBe(false);
    expect(single.text()).not.toContain("--");
  });

  it("runs a write with nothing to ask at once, and opens the file it names read-only below the row", async () => {
    const wrapper = await shown(VERBATIM);
    await wrapper.find('[data-run="POST /api/review/verbatim/scan/write"]').trigger("click");
    await settled();
    expect(outputs.postWrite).toHaveBeenCalledWith(expect.objectContaining({ path: "/api/review/verbatim/scan/write" }), { draft: DRAFT });
    expect(outputs.getOutput).toHaveBeenCalledWith("/p/content/review/x.verbatim.md");
    expect(wrapper.find("[data-run-file]").attributes("aria-label")).toBe("x.verbatim.md");
    expect(wrapper.find("[data-run-file] pre").text()).toBe("# Verbatim scan");
    expect(wrapper.find('[aria-label="Download x.verbatim.json"]').exists()).toBe(true);
    expect(wrapper.emitted("wrote")).toHaveLength(1);
    expect(useConsoleStore().last!.command).toBe("chitragupta review verbatim scan x");
    expect(wrapper.find('[data-run="POST /api/review/verbatim/scan/write"]').attributes("aria-pressed")).toBe("true");
    expect(wrapper.find('[data-field="min_run"] label').text()).toBe("Min run");
  });

  it("keeps the pressed command's focus while it runs, and starts no other", async () => {
    const wrapper = await shown(VERBATIM);
    let answer!: (payload: typeof SCANNED) => void;
    vi.mocked(outputs.postWrite).mockReturnValueOnce(new Promise((done) => (answer = done)));
    const scan = wrapper.find<HTMLButtonElement>('[data-run="POST /api/review/verbatim/scan/write"]');
    scan.element.focus();
    await scan.trigger("click");
    await settled();
    expect([scan.attributes("disabled"), scan.attributes("aria-disabled"), document.activeElement]).toEqual([undefined, "true", scan.element]);
    await wrapper.find('[data-run="GET /api/review/verbatim/overlap"]').trigger("click");
    await settled();
    expect(wrapper.find("[data-run-form]").attributes("data-for")).toBe("POST /api/review/verbatim/scan/write");
    answer(SCANNED);
    await settled();
    expect(scan.attributes("aria-disabled")).toBeUndefined();
  });

  it("waits for a command's required values, focusing its form, and prints a read to the console", async () => {
    const wrapper = await shown(VERBATIM);
    await wrapper.find('[data-run="GET /api/review/verbatim/overlap"]').trigger("click");
    await settled();
    expect(commands.getView).not.toHaveBeenCalled();
    expect(document.activeElement?.id).toBe("command-field-citekey");
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.text()).toContain("Citekey is required.");
    await wrapper.find("#command-field-citekey").setValue(KEY);
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(commands.getView).toHaveBeenCalledWith(expect.objectContaining({ path: "/api/review/verbatim/overlap" }), { draft: DRAFT, citekey: KEY });
    expect(useConsoleStore().last!.command).toBe("chitragupta review verbatim overlap x");
    expect(wrapper.find("[data-run-file]").exists()).toBe(false);
  });

  it("puts a refusal naming a field under it, and says any other in the pane", async () => {
    const wrapper = await shown(["GET /api/review/verbatim/overlap"]);
    await wrapper.find("#command-field-citekey").setValue("nope");
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("422", "citekey: no such key"));
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.find('[data-field="citekey"] [role="alert"]').text()).toBe("citekey: no such key");
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("422", "something else went wrong"));
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.find('[role="alert"].text-destructive').text()).toContain("something else went wrong");
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("no answer"));
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.text()).toContain("The server is not answering.");
    expect(useConsoleStore().entries.filter((entry) => entry.failed)).toHaveLength(3);
  });

  it("posts a tier-4 write only through its confirmation, and does nothing when it is cancelled", async () => {
    const wrapper = await shown(["POST /api/draft/dossier/declare-author"]);
    await wrapper.find("#command-field-author").setValue("ben");
    vi.mocked(authored.confirmThen).mockResolvedValueOnce(null);
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(authored.confirmThen).toHaveBeenCalledWith("/api/draft/dossier/declare-author", { draft: DRAFT, author: "ben" }, { action: "Declare author" });
    expect(wrapper.emitted("wrote")).toBeUndefined();
    vi.mocked(authored.confirmThen).mockResolvedValueOnce({ payload: { verb: "draft dossier declare-author" }, snapshot: null, gate: null });
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.emitted("wrote")).toHaveLength(1);
    expect(wrapper.find('[aria-label="Files written"]').exists()).toBe(false);
    expect(outputs.postWrite).not.toHaveBeenCalled();
  });

  it("switches figure conventions on only through the confirmation", async () => {
    const wrapper = await shown(stepOf("figure-conventions")!.runs);
    vi.mocked(authored.confirmThen).mockResolvedValueOnce(null);
    await button(wrapper, "Switch on figure conventions").trigger("click");
    await settled();
    expect(authored.confirmThen).toHaveBeenCalledWith("/api/draft/dossier/figure-conventions", { draft: DRAFT }, { action: "Switch on figure conventions" });
    expect(wrapper.emitted("wrote")).toBeUndefined();
  });

  it("shows a PDF as a file to open or download, never as text, and runs once at a time", async () => {
    vi.mocked(outputs.postWrite).mockResolvedValue({ verb: "draft render", output: "/p/content/rendered/x/survey.pdf", format: "pdf", notes: [] });
    const wrapper = await shown(["POST /api/draft/render"]);
    expect(wrapper.find('[data-field="output_format"] label').text()).toBe("Format");
    expect(wrapper.find('[data-field="input_path"]').exists()).toBe(false);
    const format = wrapper.find<HTMLSelectElement>("#command-field-output_format");
    expect(format.findAll("option").map((found) => [found.element.value, found.text()])).toEqual([["pdf", "PDF"], ["tex", "LaTeX"], ["md", "Markdown"], ["docx", "Word"]]);
    expect(format.element.value).toBe("pdf");
    await wrapper.find("form").trigger("submit");
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(outputs.postWrite).toHaveBeenCalledTimes(1);
    expect(outputs.postWrite).toHaveBeenCalledWith(expect.anything(), { input_path: DRAFT, output_format: "pdf" });
    expect(outputs.getOutput).not.toHaveBeenCalled();
    expect(wrapper.find('[aria-label="Open survey.pdf"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Open shows the PDF in a new tab.");
  });

  it("says why a written file could not be opened", async () => {
    vi.mocked(outputs.getOutput).mockRejectedValueOnce(new TypeError("network"));
    const wrapper = await shown(VERBATIM);
    await wrapper.find('[data-run="POST /api/review/verbatim/scan/write"]').trigger("click");
    await settled();
    expect(wrapper.text()).toContain("could not load (network)");
    expect(button(wrapper, "Scan").exists()).toBe(true);
  });
});

describe("the runs' helpers", () => {
  it("resolves a run to its view, labels it, and sends only the fixed values the view takes", () => {
    const style = resolve("GET /api/draft/style");
    expect([style.write, style.view.leaf, labelFor(style)]).toEqual([false, "draft style", "Style"]);
    expect(labelFor(resolve("POST /api/draft/references"))).toBe("Write the references");
    expect(sent(style, FIXED, { language: "en-GB" })).toEqual({ drafts: [DRAFT], language: "en-GB" });
    expect(sent(resolve("GET /api/draft/gate"), { book: "b" }, {})).toEqual({ book: "b" });
    expect([isText("a/b.MD"), isText("a.tex"), isText("a.pdf")]).toEqual([true, true, false]);
  });
});
