import { describe, expect, it } from "vitest";

import { defaults, nameOf, parseSettings, sameQuery, toSettingsQuery } from "@/citations/query";

const EVERY = { filters: ["work_type:review", "year:2020.."], find: "twin", sort: "year", desc: true, sel: "W1000000001" };

describe("the citation settings in the URL", () => {
  it("leave every default out", () => {
    expect(toSettingsQuery(defaults())).toEqual({});
    expect(parseSettings({})).toEqual(defaults());
  });

  it("carry every setting and read it back, a filter as it was written", () => {
    const query = toSettingsQuery(EVERY);
    expect(query).toEqual({ filter: ["work_type:review", "year:2020.."], find: "twin", sort: "year", desc: "1", sel: "W1000000001" });
    expect(parseSettings(query as never)).toEqual(EVERY);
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
