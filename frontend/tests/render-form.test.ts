import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, describe, expect, it, vi } from "vitest";

import RenderForm from "@/outputs/RenderForm.vue";
import type { Values } from "@/runs/fields";

const mounted: { unmount(): void }[] = [];

async function shown(typed: Values | null = null, refused: Record<string, string> = {}) {
  setActivePinia(createPinia());
  const wrapper = mount(RenderForm, { props: { typed, refused }, attachTo: document.body });
  mounted.push(wrapper);
  await vi.dynamicImportSettled();
  await flushPromises();
  return wrapper;
}

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
});

describe("the form Customize… opens", () => {
  it("keeps every option, asks no output format, and says which apply to LaTeX only", async () => {
    const wrapper = await shown();
    expect(wrapper.findAll("[data-field]").map((found) => found.attributes("data-field"))).toEqual([
      "documentclass",
      "fontsize",
      "papersize",
      "margin",
      "csl",
      "collapse_citations",
      "fragment",
      "index_terms",
      "omit_solutions",
    ]);
    expect(wrapper.text()).toContain("Fragment, Index terms and Omit solutions apply to the LaTeX file only.");
  });

  it("starts at its first field and gives what is typed, once", async () => {
    const wrapper = await shown();
    expect(document.activeElement).toBe(wrapper.get('[data-field="documentclass"] input').element);
    await wrapper.get('[data-field="margin"] input').setValue("2cm");
    await wrapper.get("form").trigger("submit");
    expect(wrapper.emitted("render")).toEqual([[{ margin: "2cm" }, { fields: expect.any(Array), values: expect.objectContaining({ margin: "2cm", fontsize: "" }) }]]);
  });

  it("keeps the problem beside a field it refuses, and gives nothing", async () => {
    const wrapper = await shown();
    await wrapper.get('[data-field="omit_solutions"] input').setValue(true);
    await wrapper.get("form").trigger("submit");
    expect(wrapper.get('[data-field="omit_solutions"] [role="alert"]').text()).toBe("Omit solutions needs Fragment: turn that on too.");
    expect(document.activeElement).toBe(wrapper.get('[data-field="omit_solutions"] input').element);
    expect(wrapper.emitted("render")).toBeUndefined();
    await wrapper.get('[data-field="fragment"] input').setValue(true);
    await wrapper.get("form").trigger("submit");
    expect(wrapper.emitted("render")![0]![0]).toEqual({ fragment: "true", omit_solutions: "true" });
  });

  it("opens with what was typed before, at the field the server refused", async () => {
    const wrapper = await shown({ margin: "2cm", csl: "../mine.csl" }, { csl: "`../mine.csl` is outside the project." });
    expect((wrapper.get('[data-field="margin"] input').element as HTMLInputElement).value).toBe("2cm");
    expect(wrapper.get('[data-field="csl"] [role="alert"]').text()).toContain("outside the project");
    expect(document.activeElement).toBe(wrapper.get('[data-field="csl"] input').element);
  });

  it("emits cancel", async () => {
    const wrapper = await shown();
    await wrapper.findAll("button").find((found) => found.text() === "Cancel")!.trigger("click");
    expect(wrapper.emitted("cancel")).toHaveLength(1);
  });
});
