import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { Refusal } from "@/api/client";
import ConsolePane from "@/console/ConsolePane.vue";
import { consoleText, shellCommand, verbOf } from "@/console/text";
import { logged, useConsoleStore } from "@/stores/console";
import { CONSOLE_HEIGHT_KEY, CONSOLE_MIN, CONSOLE_OPEN_KEY, useLayoutStore } from "@/stores/layout";

import { collections, HITS, items, searchAnswer } from "./corpus-data";
import { ID, job, syncResult } from "./jobs-data";
import { EVIDENCE, GATE, KEY, OUTLINE, RENDERED, SYNTHESIS } from "./steps-data";

const REFUSED = new Refusal("conflict", "", { reason: "conflict", message: "The draft changed on disk.", exit_code: 1 });

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = "";
});

describe("shellCommand", () => {
  it.each([
    ["python -m chitragupta.draft gate content/drafts/x.md --json", "chitragupta draft gate content/drafts/x.md"],
    ["python -m chitragupta doctor --json", "chitragupta doctor"],
    ["python -m chitragupta.corpus sync", "chitragupta corpus sync"],
    ["python -m chitragupta.draft retrieve search --json-out x", "chitragupta draft retrieve search --json-out x"],
    ["draft retrieve search --json", "draft retrieve search"],
    ["python -m chitragupta.draftx", "chitragupta draftx"],
  ])("writes %j as a person types it", (command, typed) => {
    expect(shellCommand(command)).toBe(typed);
  });
});

describe("consoleText", () => {
  it("prints the notes first, then every field but the envelope, by its label", () => {
    expect(consoleText(RENDERED).split("\n")).toEqual([
      "[pandoc] one warning",
      "Output: /p/content/rendered/dt-overview/survey.pdf",
      "Format: pdf",
      "Looks: —",
    ]);
  });

  it("puts one indented line per object of a list, and indents a nested object", () => {
    expect(consoleText(GATE).split("\n")).toEqual([
      "Problem: —",
      "Files:",
      "  Path: content/drafts/dt-overview/survey.md, Ok: true, Citations: 4, Unknown: —, Outside: —, Said: All 4 citations are in your corpus.",
    ]);
    const lines = consoleText(Object.fromEntries(Object.entries(syncResult()).filter(([key]) => key !== "kind"))).split("\n");
    expect(lines).toContain("Failures:");
    expect(lines).toContain("  Deterministic: 1");
    expect(lines).toContain("Bib file: papers/bibliography.bib");
    expect(lines).toContain("Parse elapsed: 1.5");
  });

  it("joins a list of scalars with commas, and prints an empty object as its label", () => {
    expect(consoleText(SYNTHESIS)).toContain("Written:");
    expect(consoleText(SYNTHESIS)).toContain(`  Id: f, Kind: single_key_run, Line: 7, Unit: paragraph, Citekeys: ${KEY}, Declared: —, Longest run: 3`);
    expect(consoleText({ verb: "v", command: "c", version: "1", keys: ["a", "b"], grid: [["a"], ["b"]] }).split("\n")).toEqual(["Keys: a, b", "Grid:", "  a", "  b"]);
  });

  it("prints a payload's lines as lines, and a field named lines that is no list as a field", () => {
    expect(consoleText(collections()).split("\n").slice(0, 1)).toEqual([collections().lines[0]]);
    expect(consoleText({ lines: 3 })).toBe("Lines: 3");
  });

  it("reads the payloads of every layer it is handed", () => {
    expect(consoleText(OUTLINE)).toContain("  Heading: One, Problem: no queries");
    expect(consoleText(EVIDENCE)).toContain("Input: content/drafts/dt-overview/survey.md");
    expect(consoleText(items(null, null))).toContain("Rows:");
    expect(consoleText(searchAnswer("twin", HITS))).toContain("Query: twin");
    expect(consoleText(job()).split("\n")[0]).toBe(`Id: ${ID}`);
  });

  it("names a route by its path", () => {
    expect(verbOf("/api/draft/dossier/snapshot")).toBe("draft dossier snapshot");
    expect(verbOf("/api/doctor")).toBe("doctor");
  });
});

describe("the console store", () => {
  it("opens the console with each entry, its command rewritten, and names a payload with none by its verb", () => {
    const layout = useLayoutStore();
    layout.setConsoleOpen(false);
    const store = useConsoleStore();
    expect(store.last).toBeNull();
    store.payload(GATE);
    expect(layout.consoleOpen).toBe(true);
    expect(store.last).toMatchObject({ command: "c", title: null, failed: false, running: false, ended: null });
    store.payload({ verb: "draft gate", problem: null });
    expect(store.last).toMatchObject({ command: null, title: "draft gate", text: "Problem: —" });
    store.payload({ scope: "read" });
    expect(store.last).toMatchObject({ command: null, title: "" });
  });

  it("names a refusal by its verb and its text, and a silent server", () => {
    const store = useConsoleStore();
    store.refused("draft gate", REFUSED);
    expect(store.last).toMatchObject({ command: null, title: "draft gate", text: "The draft changed on disk.", failed: true });
    store.refused("draft gate", new Refusal("no answer"));
    expect(store.last!.text).toBe("The server is not answering.");
  });

  it("names the webapp's own acts with no command, updates an entry, and clears and copies them", () => {
    const store = useConsoleStore();
    const id = store.webapp("Take back", "Scope: read");
    store.update(id, { text: "Scope: none", failed: true });
    store.update(999, { text: "never" });
    store.payload({ command: "python -m chitragupta.draft gate x --json", notes: [] });
    expect(store.copy()).toBe("webapp: Take back\nScope: none\n\n$ chitragupta draft gate x");
    store.clear();
    expect(store.entries).toEqual([]);
  });

  it("logs a run's answer or its refusal, and hands either back", async () => {
    await expect(logged("draft gate", Promise.resolve(GATE))).resolves.toBe(GATE);
    await expect(logged("draft gate", Promise.reject(REFUSED))).rejects.toBe(REFUSED);
    expect(useConsoleStore().entries.map((entry) => entry.failed)).toEqual([false, true]);
  });
});

describe("the console's fold and height", () => {
  it("is folded until the person opens it, and keeps a fold and a height", () => {
    const layout = useLayoutStore();
    expect(layout.consoleOpen).toBe(false);
    layout.setConsoleOpen(false);
    layout.setConsoleHeight(10);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBe("false");
    expect(localStorage.getItem(CONSOLE_HEIGHT_KEY)).toBe(String(CONSOLE_MIN));
    setActivePinia(createPinia());
    expect(useLayoutStore().consoleOpen).toBe(false);
    expect(useLayoutStore().consoleHeight).toBe(CONSOLE_MIN);
  });

  it("survives a storage that throws", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("denied");
    });
    const layout = useLayoutStore();
    expect(layout.consoleOpen).toBe(false);
    layout.setConsoleOpen(true);
    layout.setConsoleHeight(300);
    expect([layout.consoleOpen, layout.consoleHeight]).toEqual([true, 300]);
  });
});

function pane() {
  return mount(ConsolePane, { attachTo: document.body });
}

function button(wrapper: ReturnType<typeof pane>, name: string) {
  return wrapper.findAll("button").find((found) => found.text() === name)!;
}

describe("ConsolePane", () => {
  it("stays a fold bar on the narrow tier when a run starts, marked unread until a person opens it", async () => {
    const layout = useLayoutStore();
    layout.setWidth(375);
    const wrapper = pane();
    const store = useConsoleStore();
    expect(wrapper.get("[data-console-toggle]").attributes("aria-expanded")).toBe("false");
    store.payload(GATE);
    await nextTick();
    expect(wrapper.get("[data-console-toggle]").attributes("aria-expanded")).toBe("false");
    expect(wrapper.get("[data-console-last]").text()).toBe("$ c");
    expect(wrapper.find("[data-console-unread]").exists()).toBe(true);
    await wrapper.get("[data-console-toggle]").trigger("click");
    expect(wrapper.get("[data-console-toggle]").attributes("aria-expanded")).toBe("true");
    expect(wrapper.find("[data-console-unread]").exists()).toBe(false);
    store.payload(GATE);
    await nextTick();
    expect(store.unread).toBe(false);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBeNull();
    layout.setWidth(1440);
    expect(layout.consoleShown).toBe(false);
  });

  it("says nothing has run, and folds to a bar that shows the last command", async () => {
    useLayoutStore().setConsoleOpen(true);
    const wrapper = pane();
    const store = useConsoleStore();
    const log = wrapper.get("[role='log']");
    expect(log.attributes("aria-relevant")).toBe("additions");
    expect(log.text()).toContain("Nothing has run yet.");
    expect(button(wrapper, "Copy").attributes("disabled")).toBeDefined();
    await wrapper.get("[data-console-toggle]").trigger("click");
    expect(wrapper.get("[data-console-toggle]").attributes("aria-expanded")).toBe("false");
    expect(wrapper.get("[data-console-last]").text()).toBe("Nothing has run yet.");
    store.webapp("Roll back", "Draft: x");
    expect(useLayoutStore().consoleOpen).toBe(false);
    store.payload(GATE);
    expect(useLayoutStore().consoleOpen).toBe(true);
    useLayoutStore().setConsoleOpen(false);
    store.payload(GATE);
    useLayoutStore().setConsoleOpen(false);
    await nextTick();
    expect(wrapper.get("[data-console-last]").text()).toBe("$ c");
    store.refused("draft gate", REFUSED);
    useLayoutStore().setConsoleOpen(false);
    await nextTick();
    expect(wrapper.get("[data-console-last]").text()).toBe("draft gate");
  });

  it("draws each entry under its command or title, a failure marked, and a job's end", async () => {
    const wrapper = pane();
    const store = useConsoleStore();
    store.payload(GATE);
    store.refused("draft gate", REFUSED);
    const id = store.add({ command: "chitragupta corpus sync", title: "corpus sync", text: "", failed: false, running: true });
    store.update(id, { text: "n", running: false, ended: "Sync ended: Synced." });
    await nextTick();
    const entries = wrapper.findAll("article");
    expect(entries.map((entry) => entry.find("p").text().replace(/\d.*$/, "").trim())).toEqual(["$ c", "Failed: draft gate", "$ chitragupta corpus sync"]);
    expect(entries[1]!.attributes("data-failed")).toBe("true");
    expect(entries[1]!.find("pre").classes()).toContain("text-destructive");
    expect(entries[2]!.text()).toContain("Sync ended: Synced.");
    expect(entries[0]!.find("time").attributes("datetime")).toMatch(/^\d{4}-/);
  });

  it("copies and clears the entries, and says when the browser refuses the copy", async () => {
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error("denied"));
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const wrapper = pane();
    useConsoleStore().payload(GATE);
    await nextTick();
    await button(wrapper, "Copy").trigger("click");
    await flushPromises();
    expect(writeText).toHaveBeenCalledWith(useConsoleStore().copy());
    expect(wrapper.text()).toContain("Copied the console.");
    await button(wrapper, "Copy").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("The browser did not allow the copy.");
    await button(wrapper, "Clear").trigger("click");
    expect(useConsoleStore().entries).toEqual([]);
  });

  it("resizes from its handle by the arrows and a drag, and ignores other keys", async () => {
    useLayoutStore().setConsoleOpen(true);
    const wrapper = pane();
    const layout = useLayoutStore();
    const handle = wrapper.get("[data-console-handle]");
    expect(handle.attributes("aria-valuenow")).toBe("200");
    await handle.trigger("keydown", { key: "ArrowUp" });
    expect(layout.consoleHeight).toBe(216);
    await handle.trigger("keydown", { key: "ArrowDown" });
    await handle.trigger("keydown", { key: "Enter" });
    expect(layout.consoleHeight).toBe(200);
    await handle.trigger("pointerdown", { clientY: 500 });
    window.dispatchEvent(new MouseEvent("pointermove", { clientY: 450 }));
    expect(layout.consoleHeight).toBe(250);
    window.dispatchEvent(new MouseEvent("pointerup"));
    window.dispatchEvent(new MouseEvent("pointermove", { clientY: 300 }));
    expect(layout.consoleHeight).toBe(250);
    await nextTick();
    expect((wrapper.get("[role='log']").element as HTMLElement).style.height).toBe("250px");
  });

  it("is a bar with no handle below 900px, its log bounded by the screen", async () => {
    const layout = useLayoutStore();
    layout.setWidth(375);
    const wrapper = pane();
    expect(wrapper.find("[data-console-handle]").exists()).toBe(false);
    expect(wrapper.get("[role='log']").classes()).toContain("max-h-[40vh]");
  });
});
