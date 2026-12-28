import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as outputs from "@/api/outputs";
import * as files from "@/outputs/files";
import * as renderedApi from "@/api/rendered";
import MarkdownRead from "@/document/MarkdownRead.vue";
import TexRead from "@/document/TexRead.vue";
import OutputViewer from "@/outputs/OutputViewer.vue";
import PdfView from "@/outputs/PdfView.vue";

import { answer, ledgerAnswer } from "./corpus-data";
import { FOLDER, renderedFile } from "./rendered-data";
import { DRAFT } from "./steps-data";

const pdfjs = vi.hoisted(() => {
  const render = vi.fn((): { promise: Promise<void>; cancel: () => void } => ({ promise: Promise.resolve(), cancel: vi.fn() }));
  const page = { getViewport: vi.fn(({ scale }: { scale: number }) => ({ width: 600 * scale, height: 800 * scale })), render, getTextContent: vi.fn(() => Promise.resolve({ items: [] })) };
  class TextLayer {
    cancel(): void {}
    render(): Promise<void> {
      return Promise.resolve();
    }
  }
  const doc = { numPages: 3, getPage: vi.fn(() => Promise.resolve(page)) };
  const destroy = vi.fn();
  return { getDocument: vi.fn(() => ({ promise: Promise.resolve(doc), destroy })), GlobalWorkerOptions: { workerSrc: "" }, TextLayer, doc, page, render, destroy };
});

vi.mock("pdfjs-dist", () => ({ getDocument: pdfjs.getDocument, GlobalWorkerOptions: pdfjs.GlobalWorkerOptions, TextLayer: pdfjs.TextLayer }));
vi.mock("pdfjs-dist/build/pdf.worker.min.mjs?url", () => ({ default: "/assets/pdf.worker.min.mjs" }));
vi.mock("@/outputs/files", async (original) => ({ ...(await original<typeof import("@/outputs/files")>()), save: vi.fn() }));
vi.mock("@/api/outputs", () => ({ getOutput: vi.fn(), postWrite: vi.fn() }));
vi.mock("@/api/rendered", async (original) => ({ ...(await original<typeof import("@/api/rendered")>()), getRenderedMarkdown: vi.fn() }));

const RANGE_RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RANGE_RECT as DOMRect;

const MD = ["## Definitions", "", "$$s = t_r - t_w$$", "", "A budget $B$.", "", "![loop](figures/a.jpg)", "", "```", "+--+", "```"].join("\n");
const mounted: { unmount(): void }[] = [];

async function shown(format: string) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(OutputViewer, { props: { draft: DRAFT, folder: FOLDER, file: renderedFile(format) }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
  vi.mocked(renderedApi.getRenderedMarkdown).mockResolvedValue({ path: `${FOLDER}/survey.md`, text: MD });
  vi.mocked(outputs.getOutput).mockImplementation((path: string) =>
    Promise.resolve(path.endsWith(".jpg") ? new Blob([new Uint8Array([0xff, 0xd8])], { type: "image/jpeg" }) : new Blob(["\\section{A} $x^2$"], { type: "text/plain" })),
  );
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("the viewer on rendered Markdown", () => {
  it("shows the server's text with display and inline maths, the image from the rendered folder, and an ASCII figure", async () => {
    const wrapper = await shown("md");
    expect(renderedApi.getRenderedMarkdown).toHaveBeenCalledWith(DRAFT);
    expect(wrapper.findComponent(MarkdownRead).exists()).toBe(true);
    await vi.waitFor(() => expect(wrapper.find("img").attributes("src")).toMatch(/^data:image\/jpeg;base64,/));
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/figures/a.jpg`);
    expect(wrapper.find('math[display="block"]').exists()).toBe(true);
    expect(wrapper.findAll("math").length).toBeGreaterThan(1);
    expect(wrapper.find("pre").text()).toContain("+--+");
    expect(wrapper.text()).toContain("survey.md");
    expect(wrapper.text()).toContain("Markdown");
  });
});

describe("the viewer on a file with no draft behind it", () => {
  it("reads the Markdown file itself, and has no Close button when it is fixed", async () => {
    const wrapper = mount(OutputViewer, { props: { draft: null, folder: FOLDER, file: renderedFile("md"), fixed: true }, attachTo: document.body, global: { plugins: [createPinia()] } });
    mounted.push(wrapper);
    await vi.dynamicImportSettled();
    await flushPromises();
    expect(renderedApi.getRenderedMarkdown).not.toHaveBeenCalled();
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/survey.md`);
    expect(wrapper.findComponent(MarkdownRead).exists()).toBe(true);
    expect(wrapper.find('[aria-label="Close the viewer"]').exists()).toBe(false);
  });
});

describe("the viewer on rendered LaTeX", () => {
  it("shows the file with its maths rendered", async () => {
    const wrapper = await shown("tex");
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/survey.tex`);
    expect(wrapper.findComponent(TexRead).exists()).toBe(true);
    await vi.waitFor(() => expect(wrapper.find("[data-tex-read] math").exists()).toBe(true));
    expect(wrapper.text()).toContain("LaTeX · math rendered");
  });
});

describe("the viewer on a rendered PDF", () => {
  it("draws its first page with pdf.js, the bytes passed in and no WebAssembly, every asset on the page's own origin", async () => {
    const wrapper = await shown("pdf");
    expect(wrapper.findComponent(PdfView).exists()).toBe(true);
    await vi.waitFor(() => expect(pdfjs.render).toHaveBeenCalled());
    const [options] = pdfjs.getDocument.mock.calls[0]! as unknown as [Record<string, unknown>];
    expect(options.data).toBeInstanceOf(Uint8Array);
    expect(options.url).toBeUndefined();
    expect(options.useWasm).toBe(false);
    expect(String(options.wasmUrl)).toMatch(/\/pdfjs\/wasm\/$/);
    expect(String(options.iccUrl)).toMatch(/\/pdfjs\/iccs\/$/);
    expect(pdfjs.GlobalWorkerOptions.workerSrc).toBe("/assets/pdf.worker.min.mjs");
    expect(pdfjs.render).toHaveBeenCalledWith(expect.objectContaining({ canvas: wrapper.find("canvas").element }));
    expect(wrapper.get("[data-page]").text()).toBe("1 / 3");
  });

  it("moves between pages and stops at either end, and zooms", async () => {
    const wrapper = await shown("pdf");
    await vi.waitFor(() => expect(wrapper.get("[data-page]").text()).toBe("1 / 3"));
    const press = async (label: string) => {
      await wrapper.get(`[aria-label="${label}"]`).trigger("click");
      await flushPromises();
    };
    expect(wrapper.get('[aria-label="Previous page"]').attributes("disabled")).toBeDefined();
    await press("Next page");
    await press("Next page");
    expect(wrapper.get("[data-page]").text()).toBe("3 / 3");
    expect(wrapper.get('[aria-label="Next page"]').attributes("disabled")).toBeDefined();
    await press("Previous page");
    expect(wrapper.get("[data-page]").text()).toBe("2 / 3");
    expect(pdfjs.doc.getPage).toHaveBeenLastCalledWith(2);
    expect(wrapper.get("[data-zoom]").text()).toBe("100%");
    await press("Zoom in");
    expect(wrapper.get("[data-zoom]").text()).toBe("125%");
    await press("Zoom out");
    await press("Zoom out");
    expect(wrapper.get("[data-zoom]").text()).toBe("75%");
  });

  it("fits the page to the frame's width, and lets pdf.js go when it closes", async () => {
    const wrapper = await shown("pdf");
    await vi.waitFor(() => expect(wrapper.get("[data-page]").text()).toBe("1 / 3"));
    Object.defineProperty(wrapper.get(".overflow-auto.p-3").element, "clientWidth", { value: 900 });
    await wrapper.findAll("button").find((found) => found.text() === "Fit width")!.trigger("click");
    await flushPromises();
    expect(wrapper.get("[data-zoom]").text()).toBe("150%");
    wrapper.unmount();
    mounted.pop();
    expect(pdfjs.destroy).toHaveBeenCalled();
  });

  it("cancels a page still drawing before it draws the next, and says why a page could not be drawn", async () => {
    const wrapper = await shown("pdf");
    await vi.waitFor(() => expect(wrapper.get("[data-page]").text()).toBe("1 / 3"));
    const cancelled = new Error("Rendering cancelled, page 2");
    cancelled.name = "RenderingCancelledException";
    let stop: (error: Error) => void = () => {};
    const slow = { promise: new Promise<void>((_, reject) => (stop = reject)), cancel: vi.fn() };
    pdfjs.render.mockReturnValueOnce(slow);
    await wrapper.get('[aria-label="Next page"]').trigger("click");
    await wrapper.get('[aria-label="Next page"]').trigger("click");
    await flushPromises();
    expect(slow.cancel).toHaveBeenCalled();
    stop(cancelled);
    await flushPromises();
    expect(wrapper.get("[data-page]").text()).toBe("3 / 3");
    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    pdfjs.render.mockReturnValueOnce({ promise: Promise.reject(new Error("Bad XObject.")), cancel: vi.fn() });
    await wrapper.get('[aria-label="Previous page"]').trigger("click");
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("Bad XObject.");
  });

  it("draws only the last of two fast page turns, whose pages arrive together, on its one canvas", async () => {
    const wrapper = await shown("pdf");
    await vi.waitFor(() => expect(wrapper.get("[data-page]").text()).toBe("1 / 3"));
    const held: (() => void)[] = [];
    const hold = () => new Promise<typeof pdfjs.page>((done) => held.push(() => done(pdfjs.page)));
    pdfjs.doc.getPage.mockImplementationOnce(hold).mockImplementationOnce(hold);
    pdfjs.render.mockClear();
    await wrapper.get('[aria-label="Next page"]').trigger("click");
    await wrapper.get('[aria-label="Next page"]').trigger("click");
    held.forEach((release) => release());
    await flushPromises();
    expect(pdfjs.render).toHaveBeenCalledOnce();
    expect(wrapper.get("[data-page]").text()).toBe("3 / 3");
  });

  it("says why a PDF could not be drawn", async () => {
    pdfjs.getDocument.mockReturnValueOnce({ promise: Promise.reject(new Error("Invalid PDF structure.")), destroy: pdfjs.destroy });
    const wrapper = await shown("pdf");
    await vi.waitFor(() => expect(wrapper.find('[role="alert"]').exists()).toBe(true));
    expect(wrapper.get('[role="alert"]').text()).toContain("Invalid PDF structure.");
  });
});

describe("the viewer's header", () => {
  it("downloads the file and closes", async () => {
    const wrapper = await shown("tex");
    await wrapper.get('[aria-label="Download survey.tex"]').trigger("click");
    await flushPromises();
    expect(files.save).toHaveBeenCalledWith(expect.any(Blob), "survey.tex", document, URL);
    await wrapper.get('[aria-label="Close the viewer"]').trigger("click");
    expect(wrapper.emitted("close")).toHaveLength(1);
  });

  it("says why a download failed", async () => {
    const wrapper = await shown("tex");
    vi.mocked(outputs.getOutput).mockRejectedValueOnce(new Error("404"));
    await wrapper.get('[aria-label="Download survey.tex"]').trigger("click");
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("404");
  });
});

describe("the viewer while it loads, and when it cannot", () => {
  it("says it is loading, then why the file could not load", async () => {
    let fail: (error: Error) => void = () => {};
    vi.mocked(renderedApi.getRenderedMarkdown).mockReturnValueOnce(new Promise((_, reject) => (fail = reject)));
    const wrapper = await shown("md");
    expect(wrapper.text()).toContain("Loading survey.md…");
    fail(new Error("No rendered Markdown."));
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("No rendered Markdown.");
  });
});
