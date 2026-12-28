import { describe, expect, it } from "vitest";

import { type CitationsSettings, defaults, nameOf, parseSettings, sameQuery, toSettingsQuery } from "@/citations/query";

const EVERY: CitationsSettings = {
  filters: ["work_type:review", "year:2020.."],
  find: "twin",
  sort: "year",
  desc: true,
  sel: "W1000000001",
  around: ["sample_dt_overview_2024", "W1000000001"],
  direction: "cites",
  minCitedBy: 2,
  minCites: 5,
  many: 60,
  names: true,
  fit: true,
};

describe("the citation settings in the URL", () => {
  it("leave every default out", () => {
    expect(toSettingsQuery(defaults())).toEqual({});
    expect(parseSettings({})).toEqual(defaults());
  });

  it("carry every setting and read it back, a filter as it was written", () => {
    const query = toSettingsQuery(EVERY);
    expect(query).toEqual({
      filter: ["work_type:review", "year:2020.."],
      find: "twin",
      sort: "year",
      desc: "1",
      sel: "W1000000001",
      around: ["sample_dt_overview_2024", "W1000000001"],
      dir: "cites",
      cited: "2",
      cites: "5",
      many: "60",
      names: "1",
      fit: "1",
    });
    expect(parseSettings(query as never)).toEqual(EVERY);
  });

  it("say when every paper is drawn", () => {
    expect(toSettingsQuery({ ...defaults(), many: null })).toEqual({ many: "all" });
    expect(parseSettings({ many: "all" })).toEqual({ ...defaults(), many: null });
  });

  it("read a bad direction, minimum or number as the default", () => {
    expect(parseSettings({ dir: "up", cited: "0", cites: "-2", many: "lots", names: "yes", fit: "0" })).toEqual(defaults());
    expect(parseSettings({ cited: "2.5", cites: "9999999", many: "" })).toEqual(defaults());
    expect(parseSettings({ around: ["a", "a", null] })).toEqual({ ...defaults(), around: ["a"] });
  });

  it("read a bad value as the default", () => {
    expect(parseSettings({ filter: ["a:b", "a:b", "", null], find: [null], sort: "", desc: "maybe", sel: "" })).toEqual({ ...defaults(), filters: ["a:b"] });
    expect(parseSettings({ desc: "1" })).toEqual(defaults());
  });

  it("compare two queries by the state they name", () => {
    expect(sameQuery({ filter: ["a:b"] }, { filter: "a:b" })).toBe(true);
    expect(sameQuery({ sort: "year" }, {})).toBe(false);
  });
});

describe("the name a filter starts with", () => {
  it("is the longest declared one, since a name may hold a colon", () => {
    expect(nameOf("topic: area:x", ["topic", "topic: area"])).toBe("topic: area");
    expect(nameOf("topic:x", ["topic", "topic: area"])).toBe("topic");
  });

  it("is what stands before the first colon when none is declared, and all of it when there is no colon", () => {
    expect(["gone:x:y", "topic", ":x"].map((each) => nameOf(each, ["topic"]))).toEqual(["gone", "topic", ""]);
  });
});
