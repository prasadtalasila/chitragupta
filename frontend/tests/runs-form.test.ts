import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import * as book from "@/api/book";
import * as drafts from "@/api/drafts";
import CommandForm from "@/runs/CommandForm.vue";
import { blank, type Field, fieldsOf, type Values } from "@/runs/fields";
import { setShowsAgentRuns } from "@/versions/format";

import { dossierList, SPEC, VIEW } from "./runs-data";
import { agentRun, versionEntry } from "./versions-data";

vi.mock("@/api/drafts", () => ({ listDrafts: vi.fn(), listVersions: vi.fn() }));
vi.mock("@/api/book", () => ({ getSpecStatus: vi.fn() }));

const FIELDS = fieldsOf(SPEC, VIEW);
const mounted: { unmount(): void }[] = [];

async function form(fields: Field[] = FIELDS, problems: Record<string, string> = {}, busy = false, draft?: string) {
  const values = ref<Values>(blank(fields));
  const wrapper = mount(CommandForm, {
    props: { fields, problems, busy, draft, modelValue: values.value, "onUpdate:modelValue": (next: Values) => (values.value = next) },
    attachTo: document.body,
  });
  mounted.push(wrapper);
  await flushPromises();
  return { wrapper, values };
}

beforeEach(() => {
  setActivePinia(createPinia());
  vi.mocked(drafts.listDrafts).mockResolvedValue(dossierList(["one", "two"]) as never);
  vi.mocked(book.getSpecStatus).mockResolvedValue({ verb: "draft spec status", command: "", version: "1", view: "books", books: [{ book: "content/drafts/book", title: null, state: "signed" }], notes: [] });
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
});

describe("CommandForm", () => {
  it("draws one control per field by kind", async () => {
    const { wrapper } = await form();
    expect(wrapper.get("#command-field-draft").attributes()).toMatchObject({ type: "text", "aria-required": "true" });
    expect(wrapper.get("#command-field-draft").classes()).toContain("font-mono");
    expect(wrapper.get("#command-field-k").attributes("inputmode")).toBe("numeric");
    expect(wrapper.get("#command-field-ratio").attributes("inputmode")).toBe("decimal");
    expect(wrapper.get("#command-field-plain").attributes("inputmode")).toBeUndefined();
    expect(wrapper.get("#command-field-check").attributes()).toMatchObject({ type: "checkbox", role: "switch" });
    const select = wrapper.get("#command-field-unit");
    expect(select.element.tagName).toBe("SELECT");
    expect(select.findAll("option").map((option) => option.text())).toEqual(["Default", "sentence", "paragraph"]);
    expect(wrapper.get('label[for="command-field-query"]').text()).toBe("Query (required)");
  });

  it("offers Choose one in a required select", async () => {
    const fields = [{ ...FIELDS.find((field) => field.name === "unit")!, required: true }];
    const { wrapper } = await form(fields);
    expect(wrapper.get("select option").text()).toBe("Choose one");
  });

  it("wires help and hints to their control", async () => {
    const { wrapper } = await form();
    expect(wrapper.get("#command-field-k").attributes("aria-describedby")).toBe("command-field-k-help command-field-k-hint");
    expect(wrapper.get("#command-field-k-hint").text()).toBe("Default: 5");
    expect(wrapper.get("#command-field-ratio-hint").text()).toBe("Default: from config.toml");
    expect(wrapper.get("#command-field-plain").attributes("aria-describedby")).toBe("");
    expect(wrapper.get("#command-field-book-hint").text()).toBe("The book's rendered book.tex, which the CLI takes as a path.");
  });

  it("edits the values, adding and removing items of a repeatable field", async () => {
    const { wrapper, values } = await form();
    await wrapper.get("#command-field-draft").setValue("content/drafts/one.md");
    await wrapper.get("#command-field-check").setValue(true);
    await wrapper.get("#command-field-unit").setValue("paragraph");
    expect(values.value).toMatchObject({ draft: "content/drafts/one.md", check: true, unit: "paragraph" });
    const query = wrapper.get('[data-field="query"]');
    expect(query.findAll("button").map((button) => button.text())).toEqual(["Add another query"]);
    await query.get("button").trigger("click");
    await wrapper.get("#command-field-query-1").setValue("second");
    expect(wrapper.get("#command-field-query-1").attributes("aria-label")).toBe("Query 2");
    expect(values.value.query).toEqual(["", "second"]);
    await query.get('[aria-label="Remove Query 1"]').trigger("click");
    expect(values.value.query).toEqual(["second"]);
  });

  it("shows a problem under the field it names", async () => {
    const { wrapper } = await form(FIELDS, { draft: "`content/drafts/x.txt` is not a draft." });
    const control = wrapper.get("#command-field-draft");
    expect(control.attributes("aria-invalid")).toBe("true");
    expect(control.attributes("aria-describedby")).toBe("command-field-draft-help command-field-draft-problem");
    expect(wrapper.get('[data-field="draft"] [role="alert"]').text()).toBe("`content/drafts/x.txt` is not a draft.");
    expect(wrapper.get("#command-field-k").attributes("aria-invalid")).toBeUndefined();
  });

  it("suggests the drafts and books the payloads list", async () => {
    const { wrapper } = await form();
    expect(wrapper.get("#command-field-draft").attributes("list")).toBe("command-field-draft-suggest");
    expect(wrapper.findAll("#command-field-draft-suggest option").map((option) => option.attributes("value"))).toEqual([
      "content/drafts/one.md",
      "content/drafts/two.md",
    ]);
    expect(wrapper.findAll("#command-field-book-suggest option").map((option) => option.attributes("value"))).toEqual(["content/drafts/book"]);
    expect(wrapper.get("#command-field-k").attributes("list")).toBeUndefined();
  });

  it("suggests the fixed draft's snapshots newest first by directory name, labelled with their line, without the browser's history", async () => {
    vi.mocked(drafts.listVersions).mockResolvedValue({
      dossier_versions: [versionEntry(1, { label: "20261128 book print" }), versionEntry(2, { trigger: "mark-revision", taken_by: "mark-revision", revision_label: "tighten" })],
    } as never);
    const against: Field = { name: "against", label: "Against", kind: "str", many: false, required: false, choices: null, help: "", hint: "" };
    const { wrapper } = await form([against], {}, false, "content/drafts/survey.md");
    expect(drafts.listVersions).toHaveBeenCalledWith("content/drafts/survey.md");
    const input = wrapper.get("#command-field-against");
    expect(input.attributes()).toMatchObject({ list: "command-field-against-suggest", autocomplete: "off" });
    const options = wrapper.findAll("#command-field-against-suggest option");
    expect(options.map((option) => option.attributes("value"))).toEqual(["002", "001-20261128-book-print"]);
    expect(options.map((option) => option.attributes("label"))).toEqual([
      "002 · 14 Dec 2026 10:05 · mark-revision · “tighten”",
      "001 · 14 Dec 2026 10:05 · manual · 20261128 book print",
    ]);
    vi.mocked(drafts.listVersions).mockClear();
    const unfixed = await form([against]);
    expect(drafts.listVersions).not.toHaveBeenCalled();
    expect(unfixed.wrapper.get("#command-field-against").attributes("autocomplete")).toBeUndefined();
  });

  it("suggests only the snapshots that hold a dossier for a rollback's version, and every one for against", async () => {
    vi.mocked(drafts.listVersions).mockResolvedValue({
      dossier_versions: [versionEntry(2, { label: "old", has_dossier: false }), versionEntry(3, { label: "sent" })],
    } as never);
    const version: Field = { name: "version", label: "Version", kind: "str", many: false, required: true, choices: null, help: "", hint: "" };
    const against: Field = { ...version, name: "against", label: "Against", required: false };
    const { wrapper } = await form([version, against], {}, false, "content/drafts/survey.md");
    expect(wrapper.get("#command-field-version").attributes()).toMatchObject({ list: "command-field-version-suggest", autocomplete: "off" });
    expect(wrapper.findAll("#command-field-version-suggest option").map((option) => option.attributes("value"))).toEqual(["003-sent"]);
    expect(wrapper.findAll("#command-field-against-suggest option").map((option) => option.attributes("value"))).toEqual(["003-sent", "002-old"]);
  });

  it("leaves agent-run checkpoints out of the pickers until the draft shows them", async () => {
    vi.mocked(drafts.listVersions).mockResolvedValue({ dossier_versions: [versionEntry(1), agentRun(2, "end", "survey-writer")] } as never);
    const against: Field = { name: "against", label: "Against", kind: "str", many: false, required: false, choices: null, help: "", hint: "" };
    const hidden = await form([against], {}, false, "content/drafts/survey.md");
    expect(hidden.wrapper.findAll("#command-field-against-suggest option").map((option) => option.attributes("value"))).toEqual(["001"]);
    setShowsAgentRuns("content/drafts/survey.md", true);
    const shown = await form([against], {}, false, "content/drafts/survey.md");
    setShowsAgentRuns("content/drafts/survey.md", false);
    expect(shown.wrapper.findAll("#command-field-against-suggest option").map((option) => option.attributes("label"))).toEqual([
      "002 · 14 Dec 2026 10:05 · agent-run · end · survey-writer",
      "001 · 14 Dec 2026 10:05 · manual",
    ]);
  });

  it("suggests no version when no snapshot holds a dossier", async () => {
    vi.mocked(drafts.listVersions).mockResolvedValue({ dossier_versions: [{ path: "dossiers/survey/versions/002-old", has_dossier: false }] } as never);
    const version: Field = { name: "version", label: "Version", kind: "str", many: false, required: true, choices: null, help: "", hint: "" };
    const { wrapper } = await form([version], {}, false, "content/drafts/survey.md");
    expect(wrapper.findAll("#command-field-version-suggest option")).toEqual([]);
  });

  it("skips a draft with no file, and works with no suggestions when a list fails or is not needed", async () => {
    const listed = dossierList(["one"]);
    listed.dossiers[0]!.draft = null as never;
    vi.mocked(drafts.listDrafts).mockResolvedValue(listed as never);
    vi.mocked(book.getSpecStatus).mockRejectedValue(new Error("down"));
    const { wrapper } = await form();
    expect(wrapper.get("#command-field-draft").attributes("list")).toBeUndefined();
    expect(wrapper.find("datalist").exists()).toBe(false);
    vi.mocked(book.getSpecStatus).mockClear();
    vi.mocked(drafts.listDrafts).mockClear();
    await form(FIELDS.filter((field) => field.name === "k"));
    expect(drafts.listDrafts).not.toHaveBeenCalled();
    expect(book.getSpecStatus).not.toHaveBeenCalled();
  });

  it("submits, and says it is running while busy", async () => {
    const { wrapper } = await form();
    await wrapper.get("form").trigger("submit");
    expect(wrapper.emitted("submit")).toHaveLength(1);
    const running = await form(FIELDS, {}, true);
    const button = running.wrapper.get('button[type="submit"]');
    expect(button.text()).toBe("Running");
    expect(button.attributes()).toMatchObject({ disabled: "", "aria-busy": "true" });
    expect(wrapper.get('button[type="submit"]').text()).toBe("Run");
  });
});
