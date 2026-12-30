import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { click, HEAD, kind, menu, MENU, notes, panel, texts, unmountEach } from "./cards-data";
import { settle } from "./landing-dom";

describe("the capsules of a closed panel", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
  });

  it("leaves an unused type's capsule out of the closed panel under the text, whose room a second row would take", async () => {
    let unused = true;
    panel([kind("Notes", notes()), kind("Marks", { value: [] } as never, ["edit"], { unused: () => unused })]);
    await settle();
    expect(texts(`${HEAD} [data-type-chip]`)).toEqual(["Notes", "Marks"]);
    await click("[data-cards-hide]");
    expect(texts(`${HEAD} [data-type-chip]`)).toEqual(["Notes"]);
    await menu();
    expect(texts(`${MENU} [data-type-chip]`)).toEqual(["Notes", "Marks"]);
    unused = false;
    await click("[data-cards-hide]");
    await click("[data-cards-hide]");
    expect(texts(`${HEAD} [data-type-chip]`)).toEqual(["Notes", "Marks"]);
  });
});
