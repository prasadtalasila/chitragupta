import { describe, expect, it } from "vitest";

import { groupRows, linesOf, type Placed } from "@/cards/groups";
import { CHORD, isCardsKey } from "@/cards/chord";
import { CARD_SHORTCUT } from "@/cards/keys";
import { readCards } from "@/cards/state";
import type { CardRow, CardType } from "@/cards/types";

const row = (id: string, line: number, worst = 1): CardRow => ({ id, line, worst });
const type = { name: "Notes", rows: () => [] } as unknown as CardType;

function placedAt(tops: number[]): Placed[] {
  return tops.map((top, index) => ({ key: `Notes:${index}`, row: row(String(index), index + 1), type, anchor: { top, at: index } }));
}

describe("the card panel's pure parts", () => {
  it("names a group by its line, or as the whole draft when none of its rows has one, and starts a new card past one card's height", () => {
    const at = (found: CardRow) => ({ key: found.id, row: found, type, anchor: { top: 0, at: found.id === "b" ? 1 : 2 } });
    const [group] = groupRows([at(row("a", 3)), at(row("b", 3))]);
    expect([group!.rows.map((found) => found.row.id), linesOf(group!)]).toEqual([["b", "a"], "Line 3 · 2"]);
    expect(linesOf(groupRows([at(row("a", 0)), at(row("b", 0))])[0]!)).toBe("Whole draft · 2");
    expect(groupRows(placedAt([0, 60, 120, 180, 240])).map((each) => each.rows.length)).toEqual([2, 2, 1]);
  });
  it("keeps a card's key while it holds a row it held before, whichever row is first, and never gives two cards one key", () => {
    const at = (id: string, top: number, group?: string): Placed => ({ key: `Notes:${id}`, row: { ...row(id, top), group }, type, anchor: { top, at: top } });
    const before = groupRows([at("a", 10), at("b", 20), at("c", 200), at("d", 400, "asked")]);
    const keys = before.map((each) => each.key);
    expect(new Set(keys).size).toBe(3);
    const after = groupRows([at("new", 5), at("a", 10), at("b", 20), at("c", 200), at("d", 400, "asked")], before);
    expect(after.map((each) => each.key)).toEqual(keys);
    const split = groupRows([at("a", 10), at("b", 100), at("c", 200), at("d", 400, "asked"), at("e", 400, "asked")], after);
    expect(split.map((each) => each.key).filter((key) => keys.includes(key))).toEqual(keys);
    expect(new Set(split.map((each) => each.key)).size).toBe(4);
    const freed = groupRows([at("d", 10), at("e", 400, "asked")], split);
    expect(freed[1]!.key).toBe(keys[2]);
    expect(freed[0]!.key).not.toBe(keys[2]);
  });
  it("matches the cards chord on its code with Ctrl and Shift only, on every platform", () => {
    const event = (init: KeyboardEventInit) => new KeyboardEvent("keydown", { code: "Digit7", ctrlKey: true, shiftKey: true, ...init });
    expect([event({}), event({ altKey: true }), event({ metaKey: true }), event({ shiftKey: false }), event({ ctrlKey: false }), event({ code: "Digit8" })].map(isCardsKey)).toEqual([
      true,
      false,
      false,
      false,
      false,
      false,
    ]);
    expect([CHORD, CARD_SHORTCUT.keys]).toEqual(["Ctrl+Shift+7", "Ctrl+Shift+7"]);
  });
  it("reads a remembered state it cannot use as the default one, keeping what is well formed", () => {
    const stored = (value: string) => ({ getItem: () => value }) as unknown as Storage;
    const edit = { hidden: false, off: [], filter: {}, width: 320 };
    expect(readCards(stored("{"), "edit")).toEqual(edit);
    expect(readCards(stored("7"), "edit")).toEqual(edit);
    expect(readCards(null, "edit")).toEqual(edit);
    expect(readCards(null, "read")).toEqual({ ...edit, hidden: true });
    expect(readCards(stored('{"hidden":"yes","off":["Style",3],"filter":{"Style":"error","Sources":["weak",2],"Notes":["bad"]}}'), "edit")).toEqual({
      hidden: false,
      off: ["Style"],
      filter: { Notes: ["bad"] },
      width: 320,
    });
    expect(readCards(stored('{"hidden":false,"filter":7}'), "read")).toEqual(edit);
  });
});
