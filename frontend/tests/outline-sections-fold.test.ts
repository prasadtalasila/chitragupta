import { describe, expect, it, vi } from "vitest";

import { answer } from "./corpus-data";
import { FIRST, outlinePayload, outlineServer } from "./outline-data";
import { split } from "./outline-dom";
import { settle } from "./paper-dom";

describe("the picks in Sections", () => {
  it("folds each section's picks behind their count, which says how many the ledger lacks", async () => {
    outlineServer();
    await split();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-picks-fold]")).toHaveLength(2));
    const buttons = [...document.querySelectorAll<HTMLButtonElement>("[data-picks-fold]")];
    await vi.waitFor(() => expect(buttons.map((found) => found.textContent!.replace(/\s+/g, " ").trim())).toEqual(["1 pick▸", "1 pick · 1 not parsed in your corpus▸"]));
    const lists = [...document.querySelectorAll<HTMLElement>('[aria-label="Picks"]')];
    expect(lists.map((found) => found.style.display)).toEqual(["none", "none"]);
    buttons[1]!.click();
    await settle();
    expect(lists.map((found) => found.style.display)).toEqual(["none", ""]);
    expect(buttons[1]!.getAttribute("aria-expanded")).toBe("true");
    expect(document.querySelector("[data-section][aria-current]")).toBeNull();
    buttons[1]!.click();
    await settle();
    expect(lists[1]!.style.display).toBe("none");
  });

  it("shows no fold for a section with no picks", async () => {
    outlineServer({ outline: () => answer(outlinePayload({ sections: [{ heading: FIRST, brief: "b", claims: [], queries: [], picks: [] }] })) });
    await split();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-section]")?.textContent).toContain("0 picks"));
    expect(document.querySelector("[data-picks-fold]")).toBeNull();
  });
});
