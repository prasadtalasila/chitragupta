import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import HowMany from "@/graph/HowMany.vue";

const slider = (shown: number, total: number, value: number | null) => mount(HowMany, { props: { shown, total, value, noun: "papers" as const } });

describe("the slider of how many are drawn", () => {
  it.each([[10, false], [11, true]])("with %i in all is there: %s", (total, there) => {
    const found = slider(10, total, 30);
    expect(found.find("input").exists()).toBe(there);
    expect(found.text()).toBe(`10 of ${total} papers`);
  });

  it("goes from ten in tens, the last stop being all of them", async () => {
    const found = slider(30, 137, 30);
    const input = found.find("input");
    expect(input.attributes()).toMatchObject({ type: "range", min: "10", max: "140", step: "10", "aria-label": "How many papers to draw", "aria-valuetext": "30 of 137 papers" });
    await input.setValue("140");
    await input.setValue("60");
    expect(found.emitted("set")).toEqual([[null], [60]]);
  });

  it("asks for nothing until it is let go, and says meanwhile what it would show", async () => {
    const found = slider(30, 137, 30);
    const input = found.find("input");
    input.element.value = "140";
    await input.trigger("input");
    expect(found.emitted("set")).toBeUndefined();
    expect(found.text()).toBe("137 of 137 papers");
    input.element.value = "90";
    await input.trigger("input");
    expect(found.text()).toBe("90 of 137 papers");
    await input.trigger("change");
    expect(found.emitted("set")).toEqual([[90]]);
    await found.setProps({ shown: 90, value: 90 });
    expect(found.text()).toBe("90 of 137 papers");
  });

  it.each([[null, "140"], [500, "140"], [35, "40"], [3, "10"]])("stands for %s at %s", (value, at) => {
    expect(slider(137, 137, value).find("input").element.value).toBe(at);
  });

  it("goes back to what is drawn when the answer changes", async () => {
    const found = slider(30, 137, 30);
    found.find("input").element.value = "90";
    await found.find("input").trigger("input");
    await found.setProps({ shown: 25, total: 25 });
    expect(found.text()).toBe("25 of 25 papers");
  });
});
