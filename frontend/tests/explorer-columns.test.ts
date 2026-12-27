import { expect, it } from "vitest";

import { COLUMNS, GRID } from "@/explorer/columns";

it("the table has as many tracks at each width as it draws columns there", () => {
  const widthOf = (classes: string | undefined) => Number(/@\[(\d+)rem\]/.exec(classes ?? "")?.[1] ?? 0);
  const tracks = GRID.split(" ").filter((found) => found.includes("grid-cols-"));
  expect(tracks).toHaveLength(new Set(COLUMNS.map((column) => widthOf(column.from))).size);
  for (const track of tracks) {
    const drawn = COLUMNS.filter((column) => widthOf(column.from) <= widthOf(track));
    expect(track.split("_"), track).toHaveLength(drawn.length);
  }
});
