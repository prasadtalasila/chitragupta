import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useHoldsStore } from "@/stores/holds";

import { begin, CHAPTER, end, read, scene } from "./edit-here-dom";
import { settle } from "./landing-dom";

beforeEach(begin);
afterEach(end);

const lines = () => [...document.querySelectorAll("[data-tex-read] .cm-line")].map((found) => found.textContent);

describe("a LaTeX draft the agent holds", () => {
  it("shows what the agent saves, at the reader's line", async () => {
    const tick = vi.spyOn(globalThis, "setInterval");
    await read({ draft: CHAPTER });
    useHoldsStore().elsewhere[CHAPTER] = true;
    await settle();
    scene.texts[CHAPTER] = "New.\n\n\\section{Trust}\nA twin.\n\nAn end.";
    const scroll = vi.spyOn(HTMLElement.prototype, "scrollTop", "set");
    (tick.mock.calls.filter(([, every]) => every === 2000).at(-1)![0] as () => void)();
    await settle();
    expect(lines()[0]).toBe("New.");
    expect(scroll).toHaveBeenCalled();
    expect(document.querySelector("[data-edit-side]")).toBeNull();
  });
});
