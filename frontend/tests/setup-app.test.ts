import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import SetupApp from "@/setup/SetupApp.vue";

function row(name: string, extra: Record<string, unknown> = {}) {
  const [table, key] = name.split(".") as [string, string];
  return { name, table, key, kind: "text", choices: [], help: `help of ${name}`, default: "d", value: "d", guided: false, override: null, requires: null, ...extra };
}

const STATE = {
  stamp: "s1",
  unknown: [],
  settings: [
    row("bib.path", { guided: true }),
    row("parser.backend", { kind: "choice", choices: ["d", "docling"], guided: true }),
    row("parser.ocr", { kind: "bool", default: "false", value: "false" }),
    row("enrich.rerank_model", { kind: "model", choices: ["listed/model"], value: "my/model" }),
    row("logging.level", { override: "LOGGING_LEVEL" }),
  ],
};
const CLEAN = { changes: [{ name: "bib.path", old: "d", new: "mine.bib" }], errors: {}, warnings: ["a warning"], saved: false };
const NOTHING = { changes: [], errors: {}, warnings: [], saved: false };

let answers: Record<string, unknown>;
const posted = vi.fn();

beforeEach(() => {
  answers = { "/api/setup/review": NOTHING, "/api/setup/save": { ...CLEAN, saved: true } };
  posted.mockReset();
  vi.spyOn(client, "getPayload").mockResolvedValue(STATE);
  vi.spyOn(client, "postJson").mockImplementation(async (path, body) => {
    posted(path, body);
    const answer = answers[path];
    if (answer instanceof Error) throw answer;
    return answer as never;
  });
});

const mounted: ReturnType<typeof mount>[] = [];
afterEach(() => mounted.splice(0).forEach((wrapper) => wrapper.unmount()));

async function page() {
  const wrapper = mount(SetupApp, { attachTo: document.body, global: { stubs: { SetupHelp: true } } });
  mounted.push(wrapper);
  await flushPromises();
  return wrapper;
}

type Page = Awaited<ReturnType<typeof page>>;
const button = (wrapper: Page, name: string) => wrapper.findAll("button").find((found) => found.text() === name)!;
const field = (wrapper: Page, name: string) => wrapper.find(`[id="${name}"]`);

async function press(wrapper: Page, name: string) {
  await button(wrapper, name).trigger("click");
  await flushPromises();
}

describe("the setup page", () => {
  it("shows the guided settings first and every setting by table under Advanced", async () => {
    const wrapper = await page();
    expect(field(wrapper, "bib.path").exists()).toBe(true);
    expect(field(wrapper, "parser.ocr").exists()).toBe(false);
    expect(wrapper.findAll("label").map((found) => found.text())).toEqual(["bib.path", "parser.backend"]);
    await press(wrapper, "Advanced");
    expect(wrapper.findAll("summary").map((found) => found.text())).toEqual(["[bib]", "[parser]", "[enrich]", "[logging]"]);
    expect(wrapper.text()).toContain("LOGGING_LEVEL is set in the environment");
  });

  it("offers a closed set as a dropdown, keeping a model that is not listed", async () => {
    const wrapper = await page();
    await press(wrapper, "Advanced");
    const options = field(wrapper, "enrich.rerank_model").findAll("option").map((found) => found.text());
    expect(options).toEqual(["listed/model", "my/model"]);
    expect(field(wrapper, "parser.ocr").findAll("option").map((found) => found.text())).toEqual(["true", "false"]);
  });

  it("keeps an edit across tabs and sends only what differs", async () => {
    const wrapper = await page();
    await field(wrapper, "bib.path").setValue("mine.bib");
    await press(wrapper, "Advanced");
    await field(wrapper, "parser.ocr").setValue("true");
    await field(wrapper, "parser.ocr").setValue("false");
    await press(wrapper, "Guided");
    expect((field(wrapper, "bib.path").element as HTMLInputElement).value).toBe("mine.bib");
    await press(wrapper, "Review changes");
    expect(posted).toHaveBeenLastCalledWith("/api/setup/review", { edits: { "bib.path": "mine.bib" } });
  });

  it("saves only after a clean review, and asks for another after an edit", async () => {
    const wrapper = await page();
    expect(button(wrapper, "Save").attributes("disabled")).toBeDefined();
    answers["/api/setup/review"] = CLEAN;
    await field(wrapper, "bib.path").setValue("mine.bib");
    await press(wrapper, "Review changes");
    expect(wrapper.text()).toContain("a warning");
    expect(wrapper.find("table").text()).toContain("mine.bib");
    expect(button(wrapper, "Save").attributes("disabled")).toBeUndefined();
    await field(wrapper, "bib.path").setValue("other.bib");
    expect(button(wrapper, "Save").attributes("disabled")).toBeDefined();
    await press(wrapper, "Review changes");
    await press(wrapper, "Save");
    expect(posted).toHaveBeenLastCalledWith("/api/setup/save", { edits: { "bib.path": "other.bib" }, stamp: "s1" });
    expect(wrapper.text()).toContain("Setup has shut down");
  });

  it("flags what the file already holds wrong, and blocks the save", async () => {
    answers["/api/setup/review"] = { ...CLEAN, errors: { "bib.path": "bib.path must be given", "config.toml": "the loader says no" } };
    const wrapper = await page();
    expect(wrapper.text()).toContain("bib.path must be given");
    expect(wrapper.text()).toContain("the loader says no");
    expect(button(wrapper, "Save").attributes("disabled")).toBeDefined();
  });

  it("shows why the server refused", async () => {
    answers["/api/setup/save"] = new client.Refusal("conflict", "config.toml changed");
    answers["/api/setup/review"] = CLEAN;
    const wrapper = await page();
    await field(wrapper, "bib.path").setValue("mine.bib");
    await press(wrapper, "Review changes");
    await press(wrapper, "Save");
    expect(wrapper.find('[role="alert"]').text()).toContain("config.toml changed");
  });

  it("says so when the settings cannot be read", async () => {
    vi.spyOn(client, "getPayload").mockRejectedValue(new client.Refusal("no token"));
    const wrapper = await page();
    expect(wrapper.find('[role="alert"]').text()).toContain("no token");
  });

  it("says there is nothing to save, and shows an empty value as unset", async () => {
    const wrapper = await page();
    await field(wrapper, "bib.path").setValue("mine.bib");
    await press(wrapper, "Review changes");
    expect(wrapper.text()).toContain("Nothing to save");
    answers["/api/setup/review"] = { ...NOTHING, changes: [{ name: "style.language", old: "", new: "" }] };
    await press(wrapper, "Review changes");
    expect(wrapper.find("table").findAll("td").map((cell) => cell.text())).toEqual(["style.language", "unset", "unset"]);
  });

  it("shows an empty default as unset", async () => {
    vi.spyOn(client, "getPayload").mockResolvedValue({ ...STATE, settings: [row("style.language", { default: "", value: "", guided: true })] });
    const wrapper = await page();
    expect(wrapper.text()).toContain("Default: unset");
  });

  it("names the product at the top", async () => {
    const wrapper = await page();
    expect(wrapper.find("header").text().startsWith("Chitragupta")).toBe(true);
  });

  it("leaves out what the installation cannot use, and says where to look", async () => {
    const rows = [row("parser.backend", { guided: true }), row("parser.ocr", { requires: "docling" }), row("enrich.rerank", { requires: "enrich" })];
    vi.spyOn(client, "getPayload").mockResolvedValue({ ...STATE, settings: rows });
    const wrapper = await page();
    expect(wrapper.text()).toContain("Some settings are not shown");
    await press(wrapper, "Advanced");
    expect(field(wrapper, "parser.ocr").exists()).toBe(false);
    expect(wrapper.findAll("summary").map((found) => found.text())).toEqual(["[parser]"]);
  });

  it("says nothing about hidden settings when none are", async () => {
    const wrapper = await page();
    expect(wrapper.text()).not.toContain("Some settings are not shown");
  });

  it("shows doctor's checks under Installation, problems first, read once", async () => {
    const checks = [{ tag: "ok", message: "pandoc found" }, { tag: "missing", message: "no enrich extra" }];
    const read = vi.spyOn(client, "getPayload").mockImplementation(async (path) => (path === "/api/setup" ? STATE : { checks }) as never);
    const wrapper = await page();
    await press(wrapper, "Installation");
    expect(wrapper.find('[aria-label="Needs attention"]').text()).toContain("[missing]no enrich extra");
    expect(wrapper.find("details summary").text()).toBe("1 check passed");
    expect(button(wrapper, "Save")).toBeUndefined();
    await press(wrapper, "Guided");
    await press(wrapper, "Installation");
    expect(read.mock.calls.filter(([path]) => path === "/api/setup/doctor")).toHaveLength(1);
  });

  it("waits for doctor, and says when nothing needs attention", async () => {
    const checks = [{ tag: "ok", message: "a" }, { tag: "ok", message: "b" }];
    let answer: (value: unknown) => void = () => {};
    vi.spyOn(client, "getPayload").mockImplementation((path) => (path === "/api/setup" ? Promise.resolve(STATE) : new Promise((done) => (answer = done))) as never);
    const wrapper = await page();
    await press(wrapper, "Installation");
    expect(wrapper.text()).toContain("Running chitragupta doctor");
    answer({ checks });
    await flushPromises();
    expect(wrapper.text()).toContain("Nothing needs attention");
    expect(wrapper.find("details summary").text()).toBe("2 checks passed");
  });
});
