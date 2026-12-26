import { EditorView } from "@codemirror/view";
import { describe, expect, it, vi } from "vitest";

import { useLayoutStore } from "@/stores/layout";

import { answer, searchAnswer } from "./corpus-data";
import { choosePaper, hits, observer, open, press, retrieval, searched, sections, showAs, split, submit, tab, toggle, typeQuery } from "./outline-dom";
import { asked, FIRST, HIT_ROWS, outlineServer, SECOND } from "./outline-data";
import { articles, settle } from "./paper-dom";

const HERE = `&section=${encodeURIComponent(FIRST)}`;

function shown(selector: string): boolean {
  const found = document.querySelector<HTMLElement>(selector);
  for (let each = found; each; each = each.parentElement) if (each.style.display === "none") return false;
  return found !== null;
}

describe("the outline page", () => {
  it("opens the outline at full width with Retrieval off", async () => {
    const fetcher = outlineServer();
    const { router } = await split("closed");
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    expect(toggle().getAttribute("aria-pressed")).toBe("false");
    expect(toggle().textContent!.trim()).toBe("Retrieval");
    expect(retrieval()).toBeNull();
    expect(document.querySelector("[data-split] > .grid")!.className).toContain("grid-cols-1");
    expect(document.querySelector('[data-split] [role="tablist"]')).toBeNull();
    expect([...document.querySelectorAll("[data-outline-view]")].map((found) => found.textContent!.trim())).toEqual(["⫼ Side by side", "Read", "Edit", "Sections"]);
    expect(router.currentRoute.value.query.retrieval).toBeUndefined();
    expect(asked(fetcher, "/api/draft/retrieve/")).toEqual([]);
  });

  it("opens Retrieval at the right and closes it with the same button, keeping the address", async () => {
    outlineServer();
    const { router } = await split("closed", 1000, HERE);
    const replaced = vi.spyOn(router, "replace");
    const pushed = vi.spyOn(router, "push");
    await press();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", section: FIRST, retrieval: "open" });
    expect(toggle().getAttribute("aria-pressed")).toBe("true");
    expect(shown("[data-split-first] [data-outline]")).toBe(true);
    expect(shown("[data-split-second] [data-retrieval-pane]")).toBe(true);
    expect(document.activeElement).toBe(tab("Search all papers"));
    await press();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", section: FIRST });
    expect(toggle().getAttribute("aria-pressed")).toBe("false");
    expect(shown("[data-retrieval-pane]")).toBe(false);
    expect(document.activeElement).toBe(toggle());
    await press();
    expect(document.activeElement).toBe(tab("Search all papers"));
    expect([replaced.mock.calls.length, pushed.mock.calls.length]).toEqual([3, 0]);
  });

  it("takes no focus when the address opens it, now or later, nor for a press taken back", async () => {
    outlineServer();
    const { router } = await split("search");
    expect(shown("[data-retrieval-pane]")).toBe(true);
    expect(document.activeElement).toBe(document.body);
    await router.replace({ query: { step: "outline" } });
    await settle();
    expect(shown("[data-retrieval-pane]")).toBe(false);
    await router.replace({ query: { step: "outline", retrieval: "open" } });
    await settle();
    expect(shown("[data-retrieval-pane]")).toBe(true);
    expect(document.activeElement).toBe(document.body);
  });

  it("searches all papers, or reads one paper, in the pane's two tabs", async () => {
    outlineServer();
    await searched();
    expect(tab("Search all papers").getAttribute("aria-selected")).toBe("true");
    expect(shown("[data-retrieval]")).toBe(true);
    expect(shown("[data-paper-chooser]")).toBe(false);
    await open("One paper");
    expect(shown("[data-retrieval]")).toBe(false);
    await choosePaper();
    expect(document.querySelector("[data-change-paper]")).not.toBeNull();
    expect(document.querySelector("[data-pick]:not([data-hit] *)")!.textContent!.trim()).toBe(`Pick → ${FIRST}`);
    await open("Search all papers");
    expect(hits()).toHaveLength(3);
  });

  it("keeps unsaved outline edits, the query and the results when it closes and opens", async () => {
    const fetcher = outlineServer();
    await searched();
    typeQuery("asset models");
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-evidence-list]")).not.toBeNull());
    await open("One paper");
    await choosePaper();
    await showAs("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-content")).not.toBeNull());
    const editor = EditorView.findFromDOM(document.querySelector("[data-outline] .cm-editor") as HTMLElement)!;
    editor.dispatch({ changes: { from: 0, insert: "Unsaved. " } });
    await settle();
    const searches = asked(fetcher, "/api/draft/retrieve/search").length;
    await press();
    expect(articles()).toEqual([]);
    expect(editor.state.doc.toString()).toContain("Unsaved. ");
    await press();
    expect(editor.state.doc.toString()).toContain("Unsaved. ");
    expect(tab("One paper").getAttribute("aria-selected")).toBe("true");
    await vi.waitFor(() => expect(articles().some((found) => found.getAttribute("aria-current") === "true")).toBe(true));
    await open("Search all papers");
    expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("asset models");
    expect(hits()).toHaveLength(3);
    expect(document.querySelector("[data-evidence-list]")).not.toBeNull();
    expect(asked(fetcher, "/api/draft/retrieve/search")).toHaveLength(searches);
  });

  it("goes from Edit to Read with Esc, as the draft does", async () => {
    outlineServer();
    await split("closed");
    await showAs("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-content")).not.toBeNull());
    document.querySelector("[data-outline] .cm-content")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[data-outline-view="read"]')!.getAttribute("aria-pressed")).toBe("true");
  });

  it("lets a search end while the pane is closed", async () => {
    let done: (value: unknown) => void = () => undefined;
    outlineServer({ search: () => new Promise((found) => (done = found)) });
    await split("search");
    typeQuery("asset models");
    submit();
    await settle();
    await press();
    done(await answer(searchAnswer("asset models", HIT_ROWS)));
    await settle();
    await press();
    expect(hits()).toHaveLength(3);
  });

  it("allows Side by side when Retrieval is closed, and comes back to it", async () => {
    outlineServer();
    await split("closed");
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    const side = () => document.querySelector<HTMLElement>('[data-outline-view="split"]')!;
    const mode = () => document.querySelector("[data-outline] [data-document]")!.getAttribute("data-mode");
    expect(side().getAttribute("aria-disabled")).toBeNull();
    await showAs("split");
    expect([mode(), side().getAttribute("aria-pressed")]).toEqual(["split", "true"]);
    await press();
    expect(side().getAttribute("aria-disabled")).toBe("true");
    expect([mode(), document.querySelector('[data-outline-view="edit"]')!.getAttribute("aria-pressed")]).toEqual(["edit", "true"]);
    await press();
    expect([mode(), side().getAttribute("aria-pressed")]).toEqual(["split", "true"]);
  });

  it("shows two tabs where two halves do not fit", async () => {
    outlineServer();
    const { router } = await split("closed", 700);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    const list = document.querySelector('[data-split] [role="tablist"]')!;
    expect(list.getAttribute("aria-label")).toBe("Outline | Retrieval");
    expect(tab("Outline").getAttribute("aria-selected")).toBe("true");
    await press();
    expect(tab("Retrieval").getAttribute("aria-selected")).toBe("true");
    expect(toggle().getAttribute("aria-pressed")).toBe("true");
    expect([shown("[data-outline]"), shown("[data-retrieval-pane]")]).toEqual([false, true]);
    expect(document.querySelector('[aria-label="Show the outline as"]')).toBeNull();
    await press();
    expect([shown("[data-outline]"), shown("[data-retrieval-pane]"), toggle().getAttribute("aria-pressed")]).toEqual([true, false, "false"]);
    await open("Retrieval");
    expect([router.currentRoute.value.query.retrieval, toggle().getAttribute("aria-pressed"), shown("[data-retrieval-pane]")]).toEqual(["open", "true", true]);
    await open("Outline");
    expect([router.currentRoute.value.query.retrieval, toggle().getAttribute("aria-pressed"), shown("[data-outline]")]).toEqual([undefined, "false", true]);
  });

  it("is two tabs on the medium tier, and the outline's Side by side stays its own there", async () => {
    outlineServer();
    await split("closed", 1000);
    useLayoutStore().setWidth(1000);
    await settle();
    expect(tab("Outline").getAttribute("aria-selected")).toBe("true");
    await showAs("split");
    expect(document.querySelector("[data-outline] [data-document]")!.getAttribute("data-mode")).toBe("split");
    observer.resize(document.querySelector("[data-split]")!, 700);
    expect(document.querySelector("[data-tabbed]")).not.toBeNull();
  });

  it("offers no view of an outline that is not there, and still searches", async () => {
    outlineServer({ exists: false });
    await split("search");
    await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")).not.toBeNull());
    expect(document.querySelector('[aria-label="Show the outline as"]')).toBeNull();
    typeQuery("asset models");
    submit();
    await vi.waitFor(() => expect(hits()).toHaveLength(3));
  });
});

describe("another section", () => {
  it("keeps the cursor when Retrieval opens", async () => {
    outlineServer();
    const { router } = await split("closed");
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    sections()[1]!.click();
    await settle();
    await press();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", section: SECOND, retrieval: "open" });
    expect(document.querySelector("#retrieval-title")!.textContent).toBe(`Retrieved for ${SECOND}`);
  });
});
