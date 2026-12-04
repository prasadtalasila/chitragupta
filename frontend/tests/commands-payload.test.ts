import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, describe, expect, it, vi } from "vitest";

import PayloadReport from "@/commands/PayloadReport.vue";
import ReportTable from "@/commands/report/ReportTable.vue";
import { useShellStore } from "@/stores/shell";

import { stubResizeObserver } from "./helpers";

const mounted: { unmount(): void }[] = [];

function render(payload: Record<string, unknown>) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(PayloadReport, { props: { payload }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  return wrapper;
}

function rows(count: number) {
  return Array.from({ length: count }, (_, index) => ({ line: index + 1, kind: index % 2 ? "single" : "uncited" }));
}

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
});

const ENVELOPE = { verb: "review sample", version: "7.9.1", command: "chitragupta review sample --json", notes: [] as string[] };

describe("PayloadReport", () => {
  it("draws the payload's shape and hides verb and version", () => {
    const wrapper = render({
      ...ENVELOPE,
      draft: "content/drafts/a.md",
      retrieval_calls: 3,
      queries: ["twins", "state"],
      findings: [{ line: 3, kind: "uncited" }],
      counts: { total: 2, by: { kind: { uncited: 1, deep: { x: 1 } } } },
    });
    const terms = wrapper.findAll("dt").map((term) => term.text());
    expect(terms).toEqual(expect.arrayContaining(["Draft", "Retrieval calls", "Queries", "Findings", "Counts", "Total", "By", "Kind", "Uncited", "Deep"]));
    expect(terms).not.toContain("Verb");
    expect(terms).not.toContain("Version");
    expect(wrapper.text()).not.toContain("7.9.1");
    expect(wrapper.findAll("li").map((item) => item.text())).toEqual(["twins", "state"]);
    expect(wrapper.findAll("th").map((head) => head.text())).toEqual(["Line", "Kind"]);
    expect(wrapper.findAll("td").map((cell) => cell.text())).toEqual(["3", "uncited"]);
    expect(wrapper.find("pre").text()).toBe(JSON.stringify({ x: 1 }, null, 2));
    expect(wrapper.find("pre").attributes("tabindex")).toBe("0");
  });

  it("says nothing to report when every list is empty, and None for an empty list beside a full one", () => {
    expect(render({ ...ENVELOPE, findings: [], files: [] }).find('[role="status"]').text()).toBe("Nothing to report");
    const wrapper = render({ ...ENVELOPE, findings: [], files: ["a"] });
    expect(wrapper.find('[role="status"]').exists()).toBe(false);
    expect(wrapper.text()).toContain("None");
  });

  it("still shows a payload's other values when it has nothing to report", () => {
    const wrapper = render({ ...ENVELOPE, findings: [], verdict: "clean" });
    expect(wrapper.get('[role="status"]').text()).toBe("Nothing to report");
    expect(wrapper.text()).toContain("clean");
  });

  it("follows the report with its notes", () => {
    const wrapper = render({ ...ENVELOPE, notes: ["The index is stale."], ok: true });
    expect(wrapper.get('[aria-label="Notes"]').text()).toBe("The index is stale.");
  });

  it("keeps the command in a closed disclosure with a copy button", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    const wrapper = render({ ...ENVELOPE, ok: true });
    const details = wrapper.get("details");
    expect(details.attributes("open")).toBeUndefined();
    expect(details.get("summary").text()).toBe("Command");
    await details.get('[aria-label="Copy the command"]').trigger("click");
    await flushPromises();
    expect(writeText).toHaveBeenCalledWith("chitragupta review sample --json");
    expect(useShellStore().said).toBe("Copied the command");
  });

  it("has no disclosure or notes when the payload has neither", () => {
    const wrapper = render({ ok: true });
    expect(wrapper.find("details").exists()).toBe(false);
    expect(wrapper.find('[aria-label="Notes"]').exists()).toBe(false);
  });
});

describe("ReportTable", () => {
  it("draws two hundred rows in full", () => {
    const wrapper = render({ findings: rows(200) });
    expect(wrapper.find("[data-virtual]").exists()).toBe(false);
    expect(wrapper.findAll("tbody tr")).toHaveLength(200);
    expect(wrapper.get("table").element.parentElement!.getAttribute("tabindex")).toBe("0");
  });

  it("draws only the rows in view past two hundred", async () => {
    stubResizeObserver();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 800, height: 320, top: 0, bottom: 320 } as DOMRect);
    vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(320);
    const wrapper = mount(ReportTable, {
      props: { columns: [{ key: "line", label: "Line" }, { key: "kind", label: "Kind" }], rows: rows(201).map((row) => [String(row.line), row.kind]) },
      attachTo: document.body,
    });
    mounted.push(wrapper);
    await flushPromises();
    const drawn = wrapper.findAll('[role="rowgroup"] + [role="rowgroup"] [role="row"]');
    expect(wrapper.get('[role="table"]').attributes("aria-rowcount")).toBe("202");
    expect(wrapper.get("[data-virtual]").attributes("tabindex")).toBe("0");
    expect(drawn.length).toBeGreaterThan(0);
    expect(drawn.length).toBeLessThan(201);
    expect(drawn[0]!.findAll('[role="cell"]').map((cell) => cell.text())).toEqual(["1", "uncited"]);
    expect(wrapper.findAll('[role="columnheader"]').map((head) => head.text())).toEqual(["Line", "Kind"]);
  });
});
