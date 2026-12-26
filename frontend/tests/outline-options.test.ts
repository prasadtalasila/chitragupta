import { afterEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import { useOptions } from "@/outline/options";
import { specFor } from "@/runs/specs";

import { hits, split, submit, typeQuery } from "./outline-dom";
import { outlineServer } from "./outline-data";
import { settle } from "./paper-dom";

vi.mock("@/runs/specs", async (original) => {
  const real = await original<typeof import("@/runs/specs")>();
  return { ...real, specFor: vi.fn(real.specFor) };
});

afterEach(() => vi.mocked(specFor).mockClear());

function failing(times: number): void {
  for (let left = times; left; left--) vi.mocked(specFor).mockRejectedValueOnce(new TypeError("no chunk"));
}

describe("a list of options that did not load", () => {
  it("is asked for again on the next use, and once it is there never again", async () => {
    failing(2);
    const options = useOptions("search", ref(false));
    await settle();
    expect(options.fields.value).toEqual([]);
    await expect(options.given()).rejects.toThrow("no chunk");
    await expect(options.given()).resolves.toEqual({ unit: "passage" });
    await options.given();
    expect(specFor).toHaveBeenCalledTimes(3);
  });

  it("stops one search, not the next", async () => {
    failing(3);
    outlineServer();
    await split("search");
    typeQuery("asset models");
    submit();
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval-problem]")?.textContent).toContain("no chunk"));
    submit();
    await vi.waitFor(() => expect(hits()).toHaveLength(3));
    expect(document.querySelector("[data-retrieval-problem]")).toBeNull();
  });

  it("is asked for again when More opens, which says why while it is still missing", async () => {
    failing(4);
    outlineServer();
    await split("search");
    const more = document.querySelector<HTMLDetailsElement>("[data-retrieval-options]")!;
    const turn = async (open: boolean) => {
      const turned = new Promise((done) => more.addEventListener("toggle", done, { once: true }));
      more.open = open;
      await turned;
      await settle();
    };
    await turn(true);
    expect(document.querySelector("[data-retrieval-problem]")?.textContent).toContain("no chunk");
    expect(document.querySelectorAll("[data-retrieval-options] [data-field]")).toHaveLength(0);
    await turn(false);
    await turn(true);
    await vi.waitFor(() => expect(document.querySelectorAll("[data-retrieval-options] [data-field]")).toHaveLength(6));
    expect(document.querySelector("[data-retrieval-problem]")).toBeNull();
  });
});
