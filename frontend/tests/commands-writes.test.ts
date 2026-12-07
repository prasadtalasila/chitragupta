import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as book from "@/api/book";
import * as commands from "@/api/commands";
import * as drafts from "@/api/drafts";
import * as outputs from "@/api/outputs";
import * as authored from "@/authored/confirm";
import CommandView from "@/commands/CommandView.vue";
import { READ_VIEWS, writeView } from "@/commands/specs";
import type { View } from "@/stores/commands";
import { useConsoleStore } from "@/stores/console";

import { dossierList } from "./commands-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), getView: vi.fn() }));
vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn() }));
vi.mock("@/api/drafts", () => ({ listDrafts: vi.fn() }));
vi.mock("@/api/book", () => ({ getSpecStatus: vi.fn() }));
vi.mock("@/authored/confirm", () => ({ confirmThen: vi.fn() }));

const DRAFT = "content/drafts/dt-overview/survey.md";
const AGENDA = { verb: "review agenda", written: { md: "/p/content/review/dt-overview/survey.agenda.md" }, notes: [] };
const mounted: { unmount(): void }[] = [];

async function shown(view: View, query: Record<string, unknown> = {}) {
  setActivePinia(createPinia());
  const wrapper = mount(CommandView, { props: { view, query }, attachTo: document.body, global: { plugins: [createPinia()] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  vi.mocked(drafts.listDrafts).mockResolvedValue(dossierList(["a"]) as never);
  vi.mocked(book.getSpecStatus).mockRejectedValue(new Error("none"));
  vi.mocked(outputs.postWrite).mockResolvedValue(AGENDA);
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("a read view's filing button", () => {
  it("posts the form's values the route takes and lists the files filed", async () => {
    const agenda = READ_VIEWS.find((view) => view.leaf === "review agenda")!;
    const wrapper = await shown(agenda, { draft: DRAFT });
    expect(wrapper.findAll("[data-write]").map((found) => found.text())).toEqual(["File the report"]);
    await wrapper.get('[data-write="/api/review/agenda"]').trigger("click");
    await flushPromises();
    expect(outputs.postWrite).toHaveBeenCalledWith(writeView("/api/review/agenda"), { draft: DRAFT });
    expect(commands.getView).not.toHaveBeenCalled();
    expect(wrapper.find('[aria-label="Download survey.agenda.md"]').exists()).toBe(true);
    expect(useConsoleStore().entries).toHaveLength(1);
  });

  it("leaves out a field its route refuses", async () => {
    const sections = READ_VIEWS.find((view) => view.leaf === "draft dossier sections")!;
    const wrapper = await shown(sections, { draft: DRAFT, citekeys: "true" });
    await wrapper.get('[data-write="/api/draft/dossier/sections/write"]').trigger("click");
    await flushPromises();
    expect(outputs.postWrite).toHaveBeenCalledWith(writeView("/api/draft/dossier/sections/write"), { draft: DRAFT });
  });

  it("draws no filing button where the leaf has no filing write, and a read lists no file", async () => {
    vi.mocked(commands.getView).mockResolvedValue({ verb: "doctor", notes: [] });
    const doctor = READ_VIEWS.find((view) => view.leaf === "doctor")!;
    const wrapper = await shown(doctor);
    expect(wrapper.find("[data-write]").exists()).toBe(false);
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find('[aria-label="Files written"]').exists()).toBe(false);
  });
});

describe("a write view of its own", () => {
  it("runs under its own words and names itself by leaf and words", async () => {
    vi.mocked(outputs.postWrite).mockResolvedValue({ verb: "draft render", output: "/p/survey.pdf", notes: [] });
    const render = writeView("/api/draft/render");
    const wrapper = await shown(render, { input_path: DRAFT, output_format: "pdf" });
    expect(wrapper.get("h2").text()).toBe("draft render: render");
    expect(wrapper.find("[data-write]").exists()).toBe(false);
    expect(wrapper.get('button[type="submit"]').text()).toBe("Render");
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(outputs.postWrite).toHaveBeenCalledWith(render, { input_path: DRAFT, output_format: "pdf" });
    expect(wrapper.find('[aria-label="Open survey.pdf"]').exists()).toBe(true);
  });
});

describe("a write that asks first", () => {
  it("posts through its confirmation, shows the payload, and shows nothing more when cancelled", async () => {
    const stamp = writeView("/api/draft/dossier/stamp");
    vi.mocked(authored.confirmThen).mockResolvedValueOnce({ payload: { verb: "draft dossier stamp", notes: [] }, snapshot: null, gate: null });
    const wrapper = await shown(stamp, { draft: DRAFT });
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(authored.confirmThen).toHaveBeenCalledWith("/api/draft/dossier/stamp", { draft: DRAFT }, { action: "Stamp" });
    expect(outputs.postWrite).not.toHaveBeenCalled();
    expect(wrapper.text()).not.toContain("Nothing has run yet.");
    vi.mocked(authored.confirmThen).mockResolvedValueOnce(null);
    const again = await shown(stamp, { draft: DRAFT });
    await again.get("form").trigger("submit");
    await flushPromises();
    expect(again.text()).toContain("Nothing has run yet.");
  });
});
