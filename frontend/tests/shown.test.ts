import { afterEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import { useOtherView, useShown, withShown } from "@/corpus/shown";

import { mountWithApp, unmountAll } from "./helpers";

afterEach(() => unmountAll());

async function shownAt(at: string) {
  const chosen = ref<string | null>("a");
  const select = vi.fn();
  let used!: { shown: ReturnType<typeof useShown>; other: ReturnType<typeof useOtherView> };
  const Probe = defineComponent(() => {
    used = { shown: useShown(() => chosen.value, select), other: useOtherView() };
    return () => h("i");
  });
  return { ...(await mountWithApp(Probe, {}, at)), ...used, chosen, select };
}

describe("a choice shown on its entry's other view", () => {
  it.each([
    ["table", "Open in graph", "node", "/corpus/citations/graph"],
    ["graph", "Open in table", "row", "/corpus/citations/table"],
  ])("goes from the citations' %s to the other, by the same rule", async (from, name, show, path) => {
    const { router, other } = await shownAt(`/corpus/citations/${from}?sel=b&filter=x`);
    expect(other.value!.name).toBe(name);
    await other.value!.open("a");
    expect([router.currentRoute.value.path, router.currentRoute.value.query]).toEqual([path, { filter: "x", sel: "a", show }]);
  });

  it("offers none where there is no other view", async () => {
    expect((await shownAt("/corpus/usage?show=row&sel=a")).other.value).toBeNull();
  });

  it("marks only what the address chose, for the view it names", async () => {
    const { shown, chosen, router, select } = await shownAt("/corpus/citations/table?sel=a&show=row");
    expect(shown.marked.value).toBe("a");
    chosen.value = "b";
    expect(shown.marked.value).toBeNull();
    shown.letGo();
    expect(select).not.toHaveBeenCalled();
    chosen.value = "a";
    await router.push("/corpus/usage?sel=a&show=row");
    expect(shown.marked.value).toBeNull();
  });

  it("keeps the mark in the address with its choice alone", () => {
    expect(withShown({ sel: "a", q: "x" }, { sel: "a", show: "row" })).toEqual({ sel: "a", q: "x", show: "row" });
    expect(withShown({ sel: "b" }, { sel: "a", show: "row" })).toEqual({ sel: "b" });
    expect(withShown({ sel: "a" }, { sel: "a" })).toEqual({ sel: "a" });
  });
});
