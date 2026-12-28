import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { adoptToken, getBlob, Refusal } from "@/api/client";
import { getOutput, postWrite } from "@/api/outputs";
import { WRITE_VIEWS, writeView, type WriteView } from "@/runs/specs";
import { filesOf, isPdf, nameOf, open, save } from "@/outputs/files";
import OutputFiles from "@/outputs/OutputFiles.vue";

const RENDERED = { verb: "draft render", command: "c", version: "7.11.0", output: "/p/content/rendered/a/survey.pdf", format: "pdf", looks: [], notes: ["n"] };
const RENDER = writeView("/api/draft/render");

function answer(body: unknown, ok = true, status = 200) {
  return vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body), blob: () => Promise.resolve(new Blob(["%PDF"])) });
}

function urls() {
  return { createObjectURL: vi.fn(() => "blob:x"), revokeObjectURL: vi.fn() };
}

beforeEach(() => {
  const win = { location: { hash: "#token=t", pathname: "/" }, history: { replaceState: vi.fn() }, sessionStorage: { setItem: vi.fn() } };
  adoptToken(win as unknown as Window);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("the write views", () => {
  it("lists every write route the page offers, the redline's PDF among its unprinted keys", () => {
    expect(WRITE_VIEWS.filter((view) => !view.confirm)).toHaveLength(29);
    expect(writeView("/api/draft/dossier/snapshot")).toMatchObject({ leaf: "draft dossier snapshot", confirm: true });
    expect(writeView("/api/draft/diff/redline")).toMatchObject({ leaf: "draft diff", files: ["redline", "report_file"], unprinted: ["report_file", "redline"] });
    expect(WRITE_VIEWS.filter((view) => view.beside).map((view) => view.leaf)).toContain("review agenda");
  });
});

describe("filesOf", () => {
  it("takes a path, a list, a map's values and a nested key, in the keys' order, and skips the rest", () => {
    const payload = {
      output: "a.pdf",
      written: { md: "r.md", pdf: "r.pdf" },
      list: ["x.md", 3],
      look: { pdf: "l.pdf", width: 3 },
      page: null,
      none: null,
    };
    expect(filesOf(payload, ["output", "written", "list", "look.pdf", "look.width", "page.png", "none", "missing"])).toEqual([
      "a.pdf",
      "r.md",
      "r.pdf",
      "x.md",
      "l.pdf",
    ]);
  });

  it("names a file by its last part on either separator, and knows a PDF", () => {
    expect(nameOf("/p/content/rendered/a/survey.pdf")).toBe("survey.pdf");
    expect(nameOf("C:\\p\\survey.docx")).toBe("survey.docx");
    expect([isPdf("a/b.PDF"), isPdf("a/b.pdf.md")]).toEqual([true, false]);
  });
});

describe("save and open", () => {
  it("downloads through an anchor to a blob URL it revokes on the next task", () => {
    vi.useFakeTimers();
    const found = urls();
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    save(new Blob(["x"]), "survey.pdf", document, found);
    const anchor = clicked.mock.contexts[0] as HTMLAnchorElement;
    expect([anchor.download, anchor.getAttribute("href")]).toEqual(["survey.pdf", "blob:x"]);
    expect(found.revokeObjectURL).not.toHaveBeenCalled();
    vi.runAllTimers();
    expect(found.revokeObjectURL).toHaveBeenCalledWith("blob:x");
  });

  it("opens a PDF typed by the page in a new tab with no opener, revoked a minute later", () => {
    vi.useFakeTimers();
    const found = urls();
    const win = { open: vi.fn(() => null) } as unknown as Window;
    open(new Blob(["x"], { type: "text/plain" }), win, found);
    const typed = (found.createObjectURL.mock.calls[0] as unknown as [Blob])[0];
    expect(typed.type).toBe("application/pdf");
    expect(win.open).toHaveBeenCalledWith("blob:x", "_blank", "noopener");
    vi.advanceTimersByTime(59_999);
    expect(found.revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);
    expect(found.revokeObjectURL).toHaveBeenCalledWith("blob:x");
  });
});

describe("postWrite and getOutput", () => {
  it("posts the body with the token and checks the leaf's payload", async () => {
    const fetch = answer(RENDERED);
    vi.stubGlobal("fetch", fetch);
    expect(await postWrite(RENDER, { input_path: "content/drafts/a/survey.md" })).toEqual(RENDERED);
    const [path, init] = fetch.mock.calls[0]! as [string, RequestInit];
    expect([path, init.method, init.body]).toEqual(["/api/draft/render", "POST", '{"input_path":"content/drafts/a/survey.md"}']);
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer t");
  });

  it("checks a payload without the keys --json does not print yet, and keeps them", async () => {
    vi.stubGlobal("fetch", answer({ ...RENDERED, extra: "x.pdf" }));
    const view: WriteView = { ...RENDER, unprinted: ["extra"] };
    expect((await postWrite(view, {})).extra).toBe("x.pdf");
    vi.stubGlobal("fetch", answer({ ...RENDERED, extra: "x.pdf" }));
    await expect(postWrite(RENDER, {})).rejects.toMatchObject({ code: "shape" });
    vi.stubGlobal("fetch", answer("not an object"));
    await expect(postWrite(view, {})).rejects.toBeInstanceOf(Refusal);
  });

  it("fetches an output as a blob through the token", async () => {
    const fetch = answer(null);
    vi.stubGlobal("fetch", fetch);
    expect(await (await getOutput("content/rendered/a b.pdf")).text()).toBe("%PDF");
    expect(fetch.mock.calls[0]![0]).toBe("/api/output?path=content%2Frendered%2Fa+b.pdf");
    expect(await getBlob("/api/output?path=x")).toBeInstanceOf(Blob);
  });
});

describe("OutputFiles", () => {
  const FILES = ["/p/content/rendered/a/survey.pdf", "/p/content/review/a/survey.agenda.md"];

  function buttons(wrapper: ReturnType<typeof mount>) {
    return wrapper.findAll("button").map((found) => found.attributes("aria-label"));
  }

  it("offers a download for every file and an open for a PDF", () => {
    const wrapper = mount(OutputFiles, { props: { files: FILES } });
    expect(buttons(wrapper)).toEqual(["Download survey.pdf", "Open survey.pdf", "Download survey.agenda.md"]);
    expect(wrapper.find('[aria-label="Files written"]').exists()).toBe(true);
  });

  it("saves or opens what the server sends, one fetch at a time", async () => {
    let finish: (value: unknown) => void = () => undefined;
    const fetch = vi.fn(() => new Promise((done) => (finish = done)));
    vi.stubGlobal("fetch", fetch);
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    vi.stubGlobal("open", vi.fn(() => null));
    const wrapper = mount(OutputFiles, { props: { files: FILES } });
    await wrapper.find('[aria-label="Download survey.pdf"]').trigger("click");
    await wrapper.find('[aria-label="Open survey.pdf"]').trigger("click");
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(wrapper.find('[aria-label="Download survey.pdf"]').attributes("aria-busy")).toBe("true");
    finish({ ok: true, status: 200, blob: () => Promise.resolve(new Blob(["%PDF"])) });
    await vi.waitFor(() => expect(clicked).toHaveBeenCalledTimes(1));
    fetch.mockResolvedValueOnce({ ok: true, status: 200, blob: () => Promise.resolve(new Blob(["%PDF"])) });
    await nextTick();
    await wrapper.find('[aria-label="Open survey.pdf"]').trigger("click");
    await vi.waitFor(() => expect(window.open).toHaveBeenCalledTimes(1));
  });

  it("says a refusal, or that the server is not answering", async () => {
    const refusal = { refusal: { reason: "outside_project", message: "`path` resolves outside the rendered and review folders.", exit_code: 1 } };
    vi.stubGlobal("fetch", answer(refusal, false, 403));
    const wrapper = mount(OutputFiles, { props: { files: FILES } });
    await wrapper.find('[aria-label="Download survey.agenda.md"]').trigger("click");
    await vi.waitFor(() => expect(wrapper.find('[role="alert"]').text()).toContain("resolves outside"));
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network")));
    await wrapper.find('[aria-label="Download survey.agenda.md"]').trigger("click");
    await vi.waitFor(() => expect(wrapper.find('[role="alert"]').text()).toBe("The server is not answering."));
  });
});
