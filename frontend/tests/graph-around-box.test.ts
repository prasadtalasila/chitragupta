import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it } from "vitest";
import { nextTick } from "vue";

import AroundBox from "@/graph/AroundBox.vue";

const ALL = Array.from({ length: 12 }, (_, index) => ({ id: `id-${index}`, name: `Paper ${index}`, note: `${index} links` }));
const offers = (text: string) => ALL.filter((each) => each.name.toLowerCase().includes(text.toLowerCase()));

function box(chosen: { id: string; name: string; colour?: string }[] = []) {
  return mount(AroundBox, { props: { label: "Around", hint: "Type a name…", more: "Add a paper…", chosen, offers }, attachTo: document.body });
}

const input = (found: ReturnType<typeof box>) => found.find("input");
const options = (found: ReturnType<typeof box>) => found.findAll('[role="option"]');

afterEach(() => (document.body.innerHTML = ""));

describe("the box of what a graph is drawn around", () => {
  it("offers at most eight matches for what is typed, and none for nothing", async () => {
    const found = box();
    expect(input(found).attributes()).toMatchObject({ role: "combobox", "aria-expanded": "false", placeholder: "Type a name…", "aria-label": "Around: Type a name…" });
    await input(found).setValue("paper");
    expect(options(found)).toHaveLength(8);
    expect(options(found)[1]!.text()).toBe("Paper 1 1 links");
    expect(input(found).attributes("aria-expanded")).toBe("true");
    expect(input(found).attributes("aria-controls")).toBe(found.find('[role="listbox"]').attributes("id"));
    await input(found).setValue("  ");
    expect(input(found).attributes("aria-controls")).toBeUndefined();
    expect(options(found)).toHaveLength(0);
  });

  it("adds the marked one on Enter, which the arrows move, and empties itself", async () => {
    const found = box();
    await input(found).setValue("paper");
    expect(options(found)[0]!.attributes("aria-selected")).toBe("true");
    await input(found).trigger("keydown", { key: "ArrowDown" });
    await input(found).trigger("keydown", { key: "ArrowDown" });
    await input(found).trigger("keydown", { key: "ArrowUp" });
    expect(input(found).attributes("aria-activedescendant")).toBe(options(found)[1]!.attributes("id"));
    await input(found).trigger("keydown", { key: "Enter" });
    expect(found.emitted("add")).toEqual([["id-1"]]);
    expect(input(found).element.value).toBe("");
    expect(options(found)).toHaveLength(0);
  });

  it("adds what is pressed, and goes round at the ends", async () => {
    const found = box();
    await input(found).setValue("paper");
    await input(found).trigger("keydown", { key: "ArrowUp" });
    expect(options(found)[7]!.attributes("aria-selected")).toBe("true");
    await options(found)[3]!.trigger("mousedown");
    expect(found.emitted("add")).toEqual([["id-3"]]);
  });

  it("never picks from text that matches nothing, nor on leaving the box", async () => {
    const found = box();
    await input(found).setValue("no such paper");
    await input(found).trigger("keydown", { key: "ArrowDown" });
    await input(found).trigger("keydown", { key: "Enter" });
    expect(found.text()).toContain("Nothing matches");
    await input(found).setValue("paper");
    await input(found).trigger("blur");
    expect(options(found)).toHaveLength(0);
    await input(found).trigger("keydown", { key: "Enter" });
    expect(found.emitted("add")).toBeUndefined();
    await input(found).trigger("focus");
    expect(options(found)).toHaveLength(8);
  });

  it("closes the offers on Esc before it empties the box, and lets a third one through", async () => {
    const found = box();
    let through = 0;
    document.body.addEventListener("keydown", () => (through += 1));
    await input(found).setValue("paper");
    await input(found).trigger("keydown", { key: "Escape" });
    expect([options(found).length, input(found).element.value]).toEqual([0, "paper"]);
    await input(found).trigger("keydown", { key: "Escape" });
    expect([input(found).element.value, through]).toEqual(["", 0]);
    await input(found).trigger("keydown", { key: "Escape" });
    expect(through).toBe(1);
  });

  it("shows a chip for each one chosen, in its colour, and says what to add", () => {
    const found = box([{ id: "a", name: "First", colour: "bg-chosen-1" }, { id: "b", name: "Second" }]);
    expect(found.findAll("[data-around]").map((chip) => chip.text())).toEqual(["First", "Second"]);
    expect(found.find("[data-around] .bg-chosen-1").exists()).toBe(true);
    expect(found.findAll("[data-around] .size-2\\.5")).toHaveLength(1);
    expect(input(found).attributes("placeholder")).toBe("Add a paper…");
  });

  it("removes nothing on Backspace, and gives the focus to the next chip, then to the box", async () => {
    const found = box([{ id: "a", name: "First" }, { id: "b", name: "Second" }]);
    await input(found).trigger("keydown", { key: "Backspace" });
    expect(found.emitted("remove")).toBeUndefined();
    let chosen = [...found.props("chosen")];
    const onRemove = (id: string) => void found.setProps({ chosen: (chosen = chosen.filter((each) => each.id !== id)) });
    await found.setProps({ onRemove } as never);
    await found.find('[aria-label="Remove First"]').trigger("click");
    await nextTick();
    expect(found.findAll("[data-around]")).toHaveLength(1);
    expect(document.activeElement).toBe(found.find('[aria-label="Remove Second"]').element);
    await found.find('[aria-label="Remove Second"]').trigger("click");
    await nextTick();
    expect(document.activeElement).toBe(input(found).element);
  });
});
