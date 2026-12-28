import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { Layout } from "@/citations/axes";
import AxisCounts from "@/citations/AxisCounts.vue";
import AxisYears from "@/citations/AxisYears.vue";

const LAYOUT: Layout = { width: 500, height: 300, bands: [], steps: [], at: {}, column: 20 };
const texts = (found: ReturnType<typeof mount>) => found.findAll("text").map((each) => each.text());

describe("the labels of the citation graph's axes", () => {
  it("are the years in full, in two digits where a year is narrow, and left out where they would touch", () => {
    const bands = [2019, 2020, 2021, 2022].map((year, index) => ({ year, x: 52 + index * 15, width: 15 }));
    const layout = { ...LAYOUT, bands: [...bands, { year: 2023, x: 112, width: 80 }] };
    expect(texts(mount(AxisYears, { props: { layout, left: 52 } }))).toEqual(["'19", "'21", "2023"]);
  });

  it("are the powers of ten first, then the counts that have room between them", () => {
    const steps = [[10, 200, true], [20, 192, false], [50, 180, false], [100, 172, true], [1000, 100, true]].map(([count, y, strong]) => ({ count, y, strong }) as Layout["steps"][number]);
    expect(texts(mount(AxisCounts, { props: { layout: { ...LAYOUT, steps }, width: 52 } }))).toEqual(["10", "100", "1,000"]);
  });
});
