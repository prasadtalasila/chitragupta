import { describe, expect, it } from "vitest";

import { defaults, inflationOf, parseSettings, sameQuery, toSettingsQuery, type TopicsSettings } from "@/topics/query";

const EVERY: TopicsSettings = {
  pins: ["digital twin", "anomaly detection"],
  sel: "digital twin",
  paper: "sample_dt_factory_2022",
  origins: ["seed", "emergent"],
  families: ["semantic"],
  groups: 3,
  inflation: 1.5,
  answer: "path-semantic",
  q: "twin",
  hops: "all",
  open: ["digital twin", "anomaly detection"],
};

describe("the topic settings in the URL", () => {
  it("leave every default out, so the first visit has a bare URL", () => {
    expect(toSettingsQuery(defaults())).toEqual({});
    expect(parseSettings({})).toEqual(defaults());
  });

  it("carry every setting and read it back", () => {
    const query = toSettingsQuery(EVERY);
    expect(query).toEqual({
      pin: ["digital twin", "anomaly detection"],
      sel: "digital twin",
      paper: "sample_dt_factory_2022",
      origins: "seed,emergent",
      edges: "semantic",
      groups: "3",
      inflation: "1.5",
      ask: "path-semantic",
      q: "twin",
      hops: "all",
      open: ["digital twin", "anomaly detection"],
    });
    expect(parseSettings(query as never)).toEqual(EVERY);
  });

  it("read a bad value as the default, so any URL is some state", () => {
    expect(
      parseSettings({ origins: "nowhere", edges: "", groups: "0", inflation: "x", ask: "everything", hops: "9", pin: ["a", "a", ""], open: ["a", "b", "c", "d"], q: [null] }),
    ).toEqual({ ...defaults(), pins: ["a"], open: ["a", "b", "c"] });
    expect(parseSettings({ groups: "2.5" }).groups).toBe(8);
  });

  it("keep the inflation on the stored steps", () => {
    expect(inflationOf(9)).toBe(4);
    expect(inflationOf(0)).toBe(1.2);
    expect(inflationOf(2.04)).toBe(2);
    expect(parseSettings({ inflation: "1.55" }).inflation).toBe(1.6);
  });

  it("compare two queries by the state they name", () => {
    expect(sameQuery({ groups: "8", q: "" }, {})).toBe(true);
    expect(sameQuery({ groups: "3" }, {})).toBe(false);
  });
});
