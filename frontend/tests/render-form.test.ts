import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as outputs from "@/api/outputs";
import RenderForm from "@/outputs/RenderForm.vue";
import { useConsoleStore } from "@/stores/console";
import { useRenderedStore } from "@/stores/rendered";

import { DRAFT, RENDERED } from "./steps-data";

vi.mock("@/api/outputs", () => ({ postWrite: vi.fn(), getOutput: vi.fn() }));

const mounted: { unmount(): void }[] = [];

async function shown() {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(RenderForm, { props: { draft: DRAFT }, attachTo: document.body, global: { plugins: [pinia] } });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

async function settled(): Promise<void> {
  await vi.dynamicImportSettled();
  await flushPromises();
}

beforeEach(() => {
  vi.mocked(outputs.postWrite).mockResolvedValue(RENDERED);
});

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
  vi.clearAllMocks();
});

describe("the Re-render form", () => {
  it("asks no output format, and says which options apply to LaTeX only", async () => {
    const wrapper = await shown();
    expect(wrapper.find('[data-field="output_format"]').exists()).toBe(false);
    expect(wrapper.find('[data-field="input_path"]').exists()).toBe(false);
    expect(wrapper.find('[data-field="margin"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Fragment, Index terms and Omit solutions apply to the LaTeX file only.");
  });

  it("renders md, tex, pdf and docx in turn, logging each, then says what it rendered", async () => {
    const wrapper = await shown();
    await wrapper.find("form").trigger("submit");
    await settled();
    const formats = vi.mocked(outputs.postWrite).mock.calls.map(([, body]) => body.output_format);
    expect(formats).toEqual(["md", "tex", "pdf", "docx"]);
    expect(vi.mocked(outputs.postWrite).mock.calls[0]![1]).toEqual({ input_path: DRAFT, output_format: "md" });
    expect(useConsoleStore().entries).toHaveLength(4);
    const pills = wrapper.findAll("[data-pill]");
    expect(pills.map((pill) => [pill.attributes("data-pill"), pill.attributes("data-state")])).toEqual([
      ["md", "done"],
      ["tex", "done"],
      ["pdf", "done"],
      ["docx", "done"],
    ]);
    expect(pills[0]!.text()).toContain("md");
    expect(pills[0]!.find(".sr-only").text()).toContain("done");
    expect(wrapper.emitted("rendered")![0]![0]).toHaveLength(4);
  });

  it("names a format the core refused, and still renders the rest", async () => {
    const refusal = new Refusal("400", "", { reason: "refused", message: "LuaLaTeX is not installed.", exit_code: 1 });
    vi.mocked(outputs.postWrite).mockImplementation((_view, body) => (body.output_format === "pdf" ? Promise.reject(refusal) : Promise.resolve(RENDERED)));
    const wrapper = await shown();
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(wrapper.find('[data-pill="pdf"]').attributes("data-state")).toBe("failed");
    expect(wrapper.find('[data-pill="pdf"]').text()).toContain("LuaLaTeX is not installed.");
    expect(wrapper.find('[data-pill="docx"]').attributes("data-state")).toBe("done");
  });

  it("sends what is typed, focuses its first field, and renders once while busy", async () => {
    const wrapper = await shown();
    await wrapper.get('[data-field="margin"] input').setValue("2cm");
    (wrapper.vm as unknown as { focus(): void }).focus();
    expect(document.activeElement).toBe(wrapper.find("[data-render-form] input, [data-render-form] select").element);
    await wrapper.find("form").trigger("submit");
    await wrapper.find("form").trigger("submit");
    await settled();
    expect(outputs.postWrite).toHaveBeenCalledTimes(4);
    expect(vi.mocked(outputs.postWrite).mock.calls[3]![1]).toEqual({ input_path: DRAFT, margin: "2cm", output_format: "docx" });
  });

  it("says it is busy while it renders, and reads the files again even when it was closed mid-run", async () => {
    let finish: (value: typeof RENDERED) => void = () => {};
    vi.mocked(outputs.postWrite).mockImplementationOnce(() => new Promise((done) => (finish = done)));
    const wrapper = await shown();
    const refresh = vi.spyOn(useRenderedStore(), "refresh").mockResolvedValue();
    await wrapper.find("form").trigger("submit");
    expect(wrapper.emitted("busy")![0]).toEqual([true]);
    wrapper.unmount();
    mounted.pop();
    finish(RENDERED);
    await settled();
    expect(outputs.postWrite).toHaveBeenCalledTimes(4);
    expect(refresh).toHaveBeenCalledWith(DRAFT);
  });

  it("emits cancel", async () => {
    const wrapper = await shown();
    await wrapper.findAll("button").find((found) => found.text() === "Cancel")!.trigger("click");
    expect(wrapper.emitted("cancel")).toHaveLength(1);
  });
});
