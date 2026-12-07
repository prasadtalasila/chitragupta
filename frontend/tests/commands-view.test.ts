import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as book from "@/api/book";
import { Refusal } from "@/api/client";
import * as commands from "@/api/commands";
import * as drafts from "@/api/drafts";
import CommandView from "@/commands/CommandView.vue";
import { READ_VIEWS, type ReadView, type Spec } from "@/commands/specs";
import * as specs from "@/commands/specs";
import { useConnectionStore } from "@/stores/connection";
import { useConsoleStore } from "@/stores/console";

import { COVERAGE_VIEW, DOCTOR_VIEW, dossierList, GATE_VIEW, LIST_VIEW, SPEC, VIEW } from "./commands-data";

vi.mock("@/api/commands", () => ({ getView: vi.fn() }));
vi.mock("@/api/drafts", () => ({ listDrafts: vi.fn() }));
vi.mock("@/api/book", () => ({ getSpecStatus: vi.fn() }));
vi.mock("@/commands/specs", async (original) => {
  const real = await original<typeof import("@/commands/specs")>();
  return { ...real, specFor: vi.fn(real.specFor) };
});

const mounted: { unmount(): void }[] = [];
let realSpecFor: (leaf: string) => Promise<Spec>;

async function view(at: ReadView = VIEW, query: Record<string, unknown> = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(CommandView, { props: { view: at, query }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

function pending() {
  let settle!: { resolve: (payload: commands.Payload) => void; reject: (error: unknown) => void };
  vi.mocked(commands.getView).mockImplementationOnce(() => new Promise((resolve, reject) => (settle = { resolve, reject })));
  return () => settle;
}

const FILLED = { draft: "content/drafts/a.md", query: "twins" };

beforeEach(async () => {
  realSpecFor ??= (await vi.importActual<typeof import("@/commands/specs")>("@/commands/specs")).specFor;
  vi.mocked(specs.specFor).mockImplementation((leaf) => (leaf === SPEC.leaf ? Promise.resolve(SPEC) : realSpecFor(leaf)));
  vi.mocked(drafts.listDrafts).mockResolvedValue(dossierList(["a"]) as never);
  vi.mocked(book.getSpecStatus).mockRejectedValue(new Error("none"));
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
});

describe("CommandView", () => {
  it("starts idle, its form filled from the query, and runs nothing", async () => {
    const wrapper = await view(VIEW, FILLED);
    expect(wrapper.get("h2").text()).toBe("review sample");
    expect(wrapper.text()).toContain("a sample read");
    expect(wrapper.text()).toContain("Nothing has run yet.");
    expect((wrapper.get("#command-field-draft").element as HTMLInputElement).value).toBe("content/drafts/a.md");
    expect(commands.getView).not.toHaveBeenCalled();
    expect(wrapper.emitted("change")).toBeUndefined();
  });

  it("says a change on an edit, in the fixed key order", async () => {
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("#command-field-k").setValue("3");
    const [query] = wrapper.emitted<[Record<string, unknown>]>("change")!.at(-1)!;
    expect(Object.keys(query)).toEqual(["draft", "query", "k"]);
  });

  it("checks presence before asking", async () => {
    const wrapper = await view();
    await wrapper.get("form").trigger("submit");
    expect(wrapper.get('[data-field="draft"] [role="alert"]').text()).toBe("Draft is required.");
    expect(commands.getView).not.toHaveBeenCalled();
  });

  it("is busy with one request at a time, then draws the report", async () => {
    const settle = pending();
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await wrapper.get("form").trigger("submit");
    expect(commands.getView).toHaveBeenCalledTimes(1);
    expect(commands.getView).toHaveBeenCalledWith(VIEW, { draft: "content/drafts/a.md", query: ["twins"] });
    expect(wrapper.get("section").attributes("aria-busy")).toBe("true");
    expect(wrapper.text()).toContain("Running…");
    settle().resolve({ verb: "review sample", version: "1", command: "c", notes: [], findings: [{ line: 1, kind: "uncited" }] });
    await flushPromises();
    expect(wrapper.get("section").attributes("aria-busy")).toBeUndefined();
    expect(wrapper.findAll("td").map((cell) => cell.text())).toEqual(["1", "uncited"]);
    expect(useConsoleStore().last).toMatchObject({ command: "c", text: "Findings:\n  Line: 1, Kind: uncited" });
  });

  it("says nothing to report for an empty payload", async () => {
    vi.mocked(commands.getView).mockResolvedValueOnce({ verb: "review sample", findings: [] });
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("Nothing to report");
  });

  it("shows the core's refusal", async () => {
    const body = { reason: "no_ledger" as const, message: "There is no ledger yet.", exit_code: 2 };
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("no_ledger", body.message, body));
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.get('section > [role="alert"]').text()).toBe("There is no ledger yet.");
    expect(useConsoleStore().last).toMatchObject({ title: VIEW.leaf, text: "There is no ledger yet.", failed: true });
  });

  it("shows a 422 under the field it names, or above the report when it names none", async () => {
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("422", "`content/drafts/a.md` is not a draft."));
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.get('[data-field="draft"] [role="alert"]').text()).toBe("`content/drafts/a.md` is not a draft.");
    expect(wrapper.text()).toContain("Nothing has run yet.");
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("422", "`write` is not a parameter of this route."));
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find('[data-field="draft"] [role="alert"]').exists()).toBe(false);
    expect(wrapper.get('section > [role="alert"]').text()).toContain("`write` is not a parameter of this route.");
  });

  it("shows each entry of a list-shaped 422 under its field", async () => {
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("422", "k: Input should be a valid integer; draft: Field required"));
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.get('[data-field="k"] [role="alert"]').text()).toBe("k: Input should be a valid integer");
    expect(wrapper.get('[data-field="draft"] [role="alert"]').text()).toBe("draft: Field required");
  });

  it("is offline when the server does not answer, or the connection says so", async () => {
    vi.mocked(commands.getView).mockRejectedValueOnce(new Refusal("no answer"));
    const wrapper = await view(VIEW, FILLED);
    expect(wrapper.text()).not.toContain("The server is not answering.");
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.text()).toContain("The server is not answering.");
    const other = await view(VIEW, FILLED);
    useConnectionStore().link = "offline";
    await flushPromises();
    expect(other.text()).toContain("The server is not answering.");
  });

  it("drops an answer for values no longer in the form", async () => {
    const settle = pending();
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await wrapper.get("#command-field-draft").setValue("content/drafts/b.md");
    settle().resolve({ verb: "review sample", findings: [{ line: 1 }] });
    await flushPromises();
    expect(wrapper.find("td").exists()).toBe(false);
    expect(wrapper.text()).toContain("Nothing has run yet.");
    const failing = pending();
    await wrapper.get("form").trigger("submit");
    await wrapper.get("#command-field-draft").setValue("content/drafts/c.md");
    failing().reject(new Refusal("no answer"));
    await flushPromises();
    expect(wrapper.text()).not.toContain("The server is not answering.");
  });

  it("dims the last report while it runs again", async () => {
    vi.mocked(commands.getView).mockResolvedValueOnce({ verb: "review sample", ok: true });
    const wrapper = await view(VIEW, FILLED);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    const settle = pending();
    await wrapper.get("form").trigger("submit");
    expect(wrapper.get("dl").element.closest(".opacity-60")).not.toBeNull();
    settle().resolve({ verb: "review sample", ok: false });
    await flushPromises();
    expect(wrapper.find(".opacity-60").exists()).toBe(false);
  });

  it("draws the gate's form with its route-only book", async () => {
    const wrapper = await view(GATE_VIEW);
    expect(wrapper.findAll("[data-field]").map((field) => field.attributes("data-field"))).toEqual(["draft", "book"]);
    expect(wrapper.get("#command-field-book-hint").text()).toBe("The CLI gates the book's rendered book.tex by its path.");
    expect(wrapper.get("[data-field=draft]").findAll("input")).toHaveLength(1);
    expect(wrapper.get("[data-field=draft]").find("button").exists()).toBe(false);
  });

  it("draws a view for each fixture and each read-views entry", async () => {
    for (const entry of [COVERAGE_VIEW, LIST_VIEW, DOCTOR_VIEW, ...READ_VIEWS]) {
      const wrapper = await view(entry);
      expect(wrapper.get("h2").text()).toBe(entry.leaf);
      expect(wrapper.findAll("[data-field]")).toHaveLength(Object.keys(entry.fields).length + Object.keys(entry.only).length);
    }
  });
});
