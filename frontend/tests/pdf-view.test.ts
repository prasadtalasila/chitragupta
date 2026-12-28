import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import PdfView from "@/outputs/PdfView.vue";

const pdfjs = vi.hoisted(() => {
  const layers: { viewport: { scale: number }; container: HTMLElement; cancel: ReturnType<typeof vi.fn>; done: () => void }[] = [];
  const held = { layer: false };
  const text = { items: [{ str: "digital twin" }] as { str: string }[] };
  class TextLayer {
    options: { viewport: { scale: number }; container: HTMLElement };
    cancel = vi.fn();
    constructor(options: { viewport: { scale: number }; container: HTMLElement }) {
      this.options = options;
    }
    render(): Promise<void> {
      const span = document.createElement("span");
      span.textContent = text.items.map((item) => item.str).join(" ");
      return new Promise((done) => {
        const finish = () => (this.options.container.append(span), done());
        layers.push({ ...this.options, cancel: this.cancel, done: finish });
        if (!held.layer) finish();
      });
    }
  }
  const page = {
    getViewport: vi.fn(({ scale }: { scale: number }) => ({ scale, width: 600 * scale, height: 800 * scale })),
    render: vi.fn(() => ({ promise: Promise.resolve(), cancel: vi.fn() })),
    getTextContent: vi.fn(() => Promise.resolve(text)),
  };
  const doc = { numPages: 3, getPage: vi.fn(() => Promise.resolve(page)) };
  return { TextLayer, layers, held, text, page, doc, getDocument: vi.fn(() => ({ promise: Promise.resolve(doc), destroy: vi.fn() })), GlobalWorkerOptions: { workerSrc: "" } };
});

vi.mock("pdfjs-dist", () => ({ getDocument: pdfjs.getDocument, GlobalWorkerOptions: pdfjs.GlobalWorkerOptions, TextLayer: pdfjs.TextLayer }));
vi.mock("pdfjs-dist/build/pdf.worker.min.mjs?url", () => ({ default: "/worker.mjs" }));

let wrapper: VueWrapper;

const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect;

async function shown(props: Record<string, unknown> = {}): Promise<VueWrapper> {
  wrapper = mount(PdfView, { props: { blob: new Blob(["%PDF"]), ...props }, attachTo: document.body });
  await vi.dynamicImportSettled();
  await vi.waitFor(() => expect(wrapper.find("[data-text-layer] span").exists() || pdfjs.held.layer).toBe(true));
  await flushPromises();
  return wrapper;
}

const layer = () => wrapper.get("[data-text-layer]").element as HTMLElement;
const last = (name: string) => wrapper.emitted(name)?.at(-1)?.[0];

async function choose(): Promise<void> {
  layer().dispatchEvent(new Event("pointerdown", { bubbles: true }));
  const range = document.createRange();
  range.selectNodeContents(layer().querySelector("span")!);
  document.getSelection()!.removeAllRanges();
  document.getSelection()!.addRange(range);
  document.dispatchEvent(new Event("selectionchange"));
  await vi.waitFor(() => expect(last("chosen")).not.toBeNull());
}

async function empty(on: Element): Promise<void> {
  on.dispatchEvent(new Event("pointerdown", { bubbles: true }));
  document.getSelection()!.removeAllRanges();
  document.dispatchEvent(new Event("selectionchange"));
  await new Promise((done) => setTimeout(done, 200));
}

async function press(label: string): Promise<void> {
  await wrapper.get(`[aria-label="${label}"]`).trigger("click");
  await flushPromises();
}

beforeEach(() => {
  pdfjs.layers.length = 0;
  pdfjs.held.layer = false;
  pdfjs.text.items = [{ str: "digital twin" }];
  Range.prototype.getClientRects = () => [rect(300, 250, 200, 20)] as unknown as DOMRectList;
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(rect(100, 50, 1200, 1600));
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  wrapper.unmount();
  document.body.innerHTML = "";
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  pdfjs.doc.getPage.mockClear();
});

describe("where the viewer opens", () => {
  it("is the page asked for, clamped to the last one", async () => {
    await shown({ start: 2 });
    expect(wrapper.get("[data-page]").text()).toBe("2 / 3");
    wrapper.unmount();
    await shown({ start: 99 });
    expect(wrapper.get("[data-page]").text()).toBe("3 / 3");
  });

  it("is the first page at 100% when nothing is asked for", async () => {
    await shown();
    expect([wrapper.get("[data-page]").text(), wrapper.get("[data-zoom]").text()]).toEqual(["1 / 3", "100%"]);
  });

  it("fits the page to the frame when asked", async () => {
    vi.spyOn(Element.prototype, "clientWidth", "get").mockReturnValue(900);
    await shown({ fitted: true });
    expect(wrapper.get("[data-zoom]").text()).toBe("150%");
  });
});

describe("text in the page", () => {
  it("is laid out at the CSS scale, not the canvas's", async () => {
    vi.stubGlobal("devicePixelRatio", 2);
    await shown();
    expect(pdfjs.layers[0]!.viewport.scale).toBe(1);
    expect(layer().style.getPropertyValue("--total-scale-factor")).toBe("1");
    expect(wrapper.get("canvas").attributes("width")).toBe("1200");
  });

  it("says what is chosen, with its page and place", async () => {
    await shown({ start: 2 });
    await press("Zoom in");
    await press("Zoom in");
    await press("Zoom in");
    await press("Zoom in");
    await choose();
    expect(last("chosen")).toEqual({ page: 2, points: [[150, 695]], words: "digital twin" });
  });

  it("stays chosen when a press outside the page empties the selection", async () => {
    await shown();
    await choose();
    await empty(document.body);
    expect(last("chosen")).not.toBeNull();
  });

  it("is let go on a press inside the page", async () => {
    await shown();
    await choose();
    await empty(layer());
    expect(last("chosen")).toBeNull();
  });

  it("is only the part inside the page, of a selection that runs out of it at both ends", async () => {
    const before = document.body.appendChild(document.createElement("p"));
    before.textContent = "Before.";
    await shown();
    const after = document.body.appendChild(document.createElement("p"));
    after.textContent = "After.";
    layer().dispatchEvent(new Event("pointerdown", { bubbles: true }));
    document.getSelection()!.setBaseAndExtent(before.firstChild!, 0, after.firstChild!, 3);
    document.dispatchEvent(new Event("selectionchange"));
    await vi.waitFor(() => expect(last("chosen")).toMatchObject({ words: "digital twin" }));
  });

  it("is not a selection made elsewhere on the screen", async () => {
    await shown();
    const after = document.body.appendChild(document.createElement("p"));
    after.textContent = "After.";
    after.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    document.getSelection()!.selectAllChildren(after);
    document.dispatchEvent(new Event("selectionchange"));
    await new Promise((done) => setTimeout(done, 200));
    expect(last("chosen")).toBeNull();
  });

  it("is not read while a new page is on its way", async () => {
    await shown();
    pdfjs.doc.getPage.mockReturnValueOnce(new Promise(() => undefined));
    await press("Next page");
    const told = wrapper.emitted("chosen")!.length;
    await empty(layer());
    expect(wrapper.emitted("chosen")).toHaveLength(told);
  });

  it("is held to the page only while the pointer is down on it", async () => {
    await shown();
    layer().dispatchEvent(new Event("mousedown"));
    expect(layer().classList).toContain("selecting");
    document.dispatchEvent(new Event("pointerup"));
    expect(layer().classList).not.toContain("selecting");
  });

  it("is let go on another page, and the old layer cancelled and emptied", async () => {
    await shown();
    await choose();
    pdfjs.held.layer = true;
    await press("Next page");
    expect(last("chosen")).toBeNull();
    expect(pdfjs.layers[0]!.cancel).toHaveBeenCalled();
    expect(layer().querySelector("span")).toBeNull();
  });

  it("is not a page's that a newer page overtook", async () => {
    await shown();
    pdfjs.held.layer = true;
    await press("Next page");
    await press("Next page");
    pdfjs.layers.at(-2)!.done();
    await flushPromises();
    pdfjs.layers.at(-1)!.done();
    await flushPromises();
    expect(layer().querySelectorAll("span")).toHaveLength(1);
    expect(last("page")).toEqual({ page: 3, text: true });
  });

  it("is missed when a page has none", async () => {
    pdfjs.text.items = [{ str: " " }];
    await shown();
    expect(last("page")).toEqual({ page: 1, text: false });
  });
});

it("scrolls by keyboard: the page's frame takes focus and has a name", async () => {
  await shown();
  const frame = wrapper.get('[role="region"]');
  expect([frame.attributes("tabindex"), frame.attributes("aria-label")]).toEqual(["0", "The PDF's page"]);
});

describe("a viewer closed, or a page lost, while pdf.js still works", () => {
  const unhandled = vi.fn();
  beforeEach(() => void process.on("unhandledRejection", unhandled));
  afterEach(() => {
    process.off("unhandledRejection", unhandled);
    unhandled.mockClear();
  });
  const turn = () => new Promise((done) => setTimeout(done, 20));

  it.each([
    ["page", () => pdfjs.doc.getPage],
    ["text", () => pdfjs.page.getTextContent],
  ])("leaves no error behind when its %s is refused after closing", async (_, asked) => {
    await shown();
    let refuse: (error: Error) => void = () => undefined;
    (asked() as ReturnType<typeof vi.fn>).mockReturnValueOnce(new Promise((_done, no) => (refuse = no)));
    await press("Next page");
    wrapper.unmount();
    refuse(new Error("Transport destroyed"));
    await turn();
    expect(unhandled).not.toHaveBeenCalled();
  });

  it("says when a page cannot be read", async () => {
    await shown();
    pdfjs.doc.getPage.mockRejectedValueOnce(new Error("Bad page."));
    await press("Next page");
    expect(wrapper.get('[role="alert"]').text()).toContain("Bad page.");
  });

  it("counts a page whose text cannot be read as one with none", async () => {
    await shown();
    pdfjs.page.getTextContent.mockRejectedValueOnce(new Error("Bad text."));
    await press("Next page");
    expect(last("page")).toEqual({ page: 2, text: false });
  });
});

describe("a cited passage", () => {
  it("is outlined on its own page only, and brought into view", async () => {
    await shown({ start: 2, outline: { page: 2, box: [10, 90, 60, 70] } });
    const cited = wrapper.get("[data-cited]").element as HTMLElement;
    expect([cited.style.left, cited.style.top, cited.style.width, cited.style.height]).toEqual(["10px", "710px", "50px", "20px"]);
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledOnce();
    await press("Previous page");
    expect(wrapper.find("[data-cited]").exists()).toBe(false);
    await press("Next page");
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledOnce();
  });

  it("is outlined when its box arrives after the page, and not while there is none", async () => {
    await shown();
    await wrapper.setProps({ outline: { page: 1, box: [10, 90, 60, 70] } });
    expect(wrapper.find("[data-cited]").exists()).toBe(true);
    await wrapper.setProps({ outline: null });
    expect(wrapper.find("[data-cited]").exists()).toBe(false);
  });
});
