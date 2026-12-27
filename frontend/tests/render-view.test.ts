import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as outputs from "@/api/outputs";
import * as files from "@/outputs/files";
import OutputViewer from "@/outputs/OutputViewer.vue";
import RenderView from "@/outputs/RenderView.vue";
import { clock, sizeOf } from "@/outputs/stamps";
import { useRenderedStore } from "@/stores/rendered";

import { missing, rendered, renderedFile } from "./rendered-data";
import { DRAFT } from "./steps-data";

vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn(() => Promise.resolve(new Blob(["x"]))) }));

vi.mock("@/api/rendered", async (original) => ({ ...(await original<typeof import("@/api/rendered")>()), getRenderedMarkdown: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/outputs/files", async (original) => ({ ...(await original<typeof import("@/outputs/files")>()), save: vi.fn(), open: vi.fn() }));

const mounted: { unmount(): void }[] = [];

async function shown(seed: ReturnType<typeof rendered> | null = rendered(), load: Partial<{ state: "loading" | "ready" | "error" | "offline"; problem: string | null }> = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const store = useRenderedStore();
  store.drafts[DRAFT] = { state: "ready", files: seed, problem: null, ...load };
  const refresh = vi.spyOn(store, "refresh").mockResolvedValue();
  const wrapper = mount(RenderView, { props: { draft: DRAFT }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return { wrapper, refresh };
}

function card(wrapper: Awaited<ReturnType<typeof shown>>["wrapper"], format: string) {
  return wrapper.get(`[data-card="${format}"]`);
}

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("the Render panel's status", () => {
  it("says the draft changed when an output is older, and tags each old file", async () => {
    const files = rendered({ files: [renderedFile("pdf", { stale: true }), renderedFile("md"), renderedFile("tex", { stale: true }), renderedFile("docx")] });
    const { wrapper, refresh } = await shown(files);
    expect(refresh).toHaveBeenCalledWith(DRAFT);
    expect(wrapper.get("[data-render-status]").text()).toContain("Draft changed since last render.");
    expect(wrapper.get("[data-render-status]").text()).toContain("the files below are out of date.");
    expect(card(wrapper, "pdf").text()).toContain("old");
    expect(card(wrapper, "md").text()).not.toContain("old");
    expect(card(wrapper, "tex").text()).toContain("old");
  });

  it("says up to date when nothing is older than the draft", async () => {
    const { wrapper } = await shown();
    expect(wrapper.get("[data-render-status]").text()).toContain("Up to date.");
    expect(wrapper.get('[aria-label="Rendered files"]').text()).not.toContain("old");
  });

  it("says not rendered yet, with four dashed cards and no buttons, when nothing exists", async () => {
    const { wrapper } = await shown(rendered({ files: ["pdf", "md", "tex", "docx"].map(missing) }));
    expect(wrapper.get("[data-render-status]").text()).toContain("Not rendered yet.");
    for (const format of ["pdf", "md", "tex", "docx"]) {
      expect(card(wrapper, format).text()).toContain("not rendered yet");
      expect(card(wrapper, format).text()).toContain("Render creates it");
      expect(card(wrapper, format).findAll("button")).toHaveLength(0);
    }
  });
});

describe("the Render panel before its files load", () => {
  it("says nothing before its first load", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    vi.spyOn(useRenderedStore(), "refresh").mockResolvedValue();
    const wrapper = mount(RenderView, { props: { draft: DRAFT }, global: { plugins: [pinia] } });
    mounted.push(wrapper);
    expect(wrapper.get("[data-render-status]").text()).toBe("");
    expect(wrapper.find("[data-card]").exists()).toBe(false);
  });

  it("says why a reload failed while it still shows the files it had", async () => {
    const { wrapper } = await shown(rendered(), { state: "error", problem: "The list could not load (500)." });
    expect(wrapper.get('[role="alert"]').text()).toBe("The list could not load (500).");
    expect(wrapper.find("[data-card]").exists()).toBe(true);
    const offline = (await shown(rendered(), { state: "offline" })).wrapper;
    expect(offline.text()).toContain("The server is not answering; these files were read earlier.");
  });

  it("says it is loading, why a load failed, or that the server is silent", async () => {
    expect((await shown(null, { state: "loading" })).wrapper.get("[data-render-status]").text()).toBe("Loading the rendered files…");
    expect((await shown(null, { state: "error", problem: "No such draft." })).wrapper.get('[role="alert"]').text()).toBe("No such draft.");
    expect((await shown(null, { state: "offline" })).wrapper.get("[data-render-status]").text()).toBe("The server is not answering.");
  });
});

describe("the Render panel's cards", () => {
  it("downloads a file, opens the PDF in a new tab, and fetches one file at a time", async () => {
    let release: (blob: Blob) => void = () => {};
    vi.mocked(outputs.getOutput).mockImplementationOnce(() => new Promise((done) => (release = done)));
    const { wrapper } = await shown();
    await wrapper.get('[aria-label="Download survey.pdf"]').trigger("click");
    await wrapper.get('[aria-label="Download survey.md"]').trigger("click");
    release(new Blob(["x"]));
    await flushPromises();
    expect(outputs.getOutput).toHaveBeenCalledTimes(1);
    expect(outputs.getOutput).toHaveBeenCalledWith("content/rendered/dt-overview/survey.pdf");
    expect(files.save).toHaveBeenCalledWith(expect.any(Blob), "survey.pdf", document, URL);
    await wrapper.get('[aria-label="Open survey.pdf"]').trigger("click");
    await flushPromises();
    expect(files.open).toHaveBeenCalledWith(expect.any(Blob), window, URL);
  });

  it("says why a file could not be fetched", async () => {
    vi.mocked(outputs.getOutput).mockRejectedValueOnce(new Error("404"));
    const { wrapper } = await shown();
    await wrapper.get('[aria-label="Download survey.md"]').trigger("click");
    await flushPromises();
    expect(wrapper.get('[role="alert"]').text()).toContain("404");
  });

  it("opens the file being viewed below the cards, in view, and Close shuts it", async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const { wrapper } = await shown();
    expect(wrapper.findComponent(OutputViewer).exists()).toBe(false);
    await wrapper.get('[aria-label="View survey.md"]').trigger("click");
    expect(wrapper.get('[aria-label="View survey.md"]').attributes("aria-pressed")).toBe("true");
    expect(wrapper.get('[aria-label="View survey.pdf"]').attributes("aria-pressed")).toBe("false");
    const viewer = wrapper.findComponent(OutputViewer);
    expect(scrolled.mock.contexts).toEqual([viewer.element]);
    Reflect.deleteProperty(Element.prototype, "scrollIntoView");
    expect(viewer.props("file")).toEqual(renderedFile("md"));
    expect(viewer.props("folder")).toBe("content/rendered/dt-overview");
    viewer.vm.$emit("close");
    await flushPromises();
    expect(wrapper.findComponent(OutputViewer).exists()).toBe(false);
  });

  it("offers View and Download for the viewable files, Download only for Word, and Open for the PDF", async () => {
    const { wrapper } = await shown();
    const names = (format: string) => card(wrapper, format).findAll("button").map((found) => found.attributes("aria-label"));
    expect(names("pdf")).toEqual(["View survey.pdf", "Download survey.pdf", "Open survey.pdf"]);
    expect(names("md")).toEqual(["View survey.md", "Download survey.md"]);
    expect(names("docx")).toEqual(["Download survey.docx"]);
  });
});

describe("a size in words", () => {
  it("is bytes, kilobytes or megabytes", () => {
    expect([sizeOf(512), sizeOf(2048), sizeOf(1.5 * 1024 * 1024)]).toEqual(["512 B", "2 KB", "1.5 MB"]);
  });
});

describe("a time in words", () => {
  it("is the hour and minute today, and the date before it on another day", () => {
    const at = new Date("2026-12-11T10:42:00Z");
    const pad = (n: number) => String(n).padStart(2, "0");
    const hm = `${pad(at.getHours())}:${pad(at.getMinutes())}`;
    expect(clock("2026-12-11T10:42:00Z", new Date(at.getTime() + 60_000))).toBe(hm);
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    expect(clock("2026-12-11T10:42:00Z", new Date(at.getTime() + 3 * 86_400_000))).toBe(`${at.getDate()} ${months[at.getMonth()]} ${hm}`);
  });
});
