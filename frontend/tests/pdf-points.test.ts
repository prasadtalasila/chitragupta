import { describe, expect, it } from "vitest";

import { MAX_POINTS, placeOf, pointsOf } from "@/outputs/pdfPoints";

const SHEET = { left: 100, top: 50, width: 1200, height: 1600 };

describe("a selection on a drawn page, in PDF points", () => {
  it("gives a rectangle's centre from the bottom left, whatever the zoom", () => {
    expect(pointsOf([{ left: 300, top: 250, width: 200, height: 20 }], SHEET, 2)).toEqual([[150, 695]]);
    expect(pointsOf([{ left: 200, top: 150, width: 100, height: 10 }], { ...SHEET, width: 600, height: 800 }, 1)).toEqual([[150, 695]]);
  });

  it("drops empty rectangles and ones off the sheet", () => {
    const rects = [{ left: 300, top: 250, width: 0, height: 20 }, { left: 300, top: 250, width: 20, height: 0 }, { left: 0, top: 250, width: 20, height: 20 }, { left: 300, top: 1700, width: 20, height: 20 }];
    expect(pointsOf(rects, SHEET, 2)).toEqual([]);
  });

  it("thins many rectangles, first and last kept", () => {
    const rects = Array.from({ length: 500 }, (_, at) => ({ left: 100 + at, top: 250, width: 2, height: 20 }));
    const points = pointsOf(rects, SHEET, 1);
    expect(points).toHaveLength(MAX_POINTS);
    expect([points[0]![0], points.at(-1)![0]]).toEqual([1, 500]);
  });
});

describe("a passage's box over the drawn page", () => {
  const placed = { left: "20px", top: "20px", width: "100px", height: "40px" };

  it("is placed from the top left at the zoom", () => {
    expect(placeOf([10, 90, 60, 70], 2, 200)).toEqual(placed);
  });

  it("is placed the same way when its top and bottom are swapped", () => {
    expect(placeOf([10, 70, 60, 90], 2, 200)).toEqual(placed);
  });
});
