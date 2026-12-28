import { describe, expect, it } from "vitest";

import { defaults, inflationOf, parseSettings, sameQuery, toSettingsQuery, type TopicsSettings } from "@/topics/query";

const EVERY: TopicsSettings = {
  pins: ["digital twin", "anomaly detection"],
  sel: "digital twin",
  link: null,
  origins: ["seed", "emergent"],
  families: ["semantic"],
  groups: 3,
  inflation: 1.5,
  answer: "path-semantic",
  q: "twin",
  hops: "all",
  papers: 3,
  many: 50,
  names: false,
  grouped: false,
  opened: ["digital twin", "a group"],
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
      origins: "seed,emergent",
      edges: "semantic",
      groups: "3",
      inflation: "1.5",
      ask: "path-semantic",
      q: "twin",
      hops: "all",
      papers: "3",
      many: "50",
      names: "0",
      opened: ["digital twin", "a group"],
    });
    expect(parseSettings(query as never)).toEqual(EVERY);
  });

  it("carry a link, the groups with all of them open, and every topic drawn", () => {
    const state: TopicsSettings = { ...defaults(), link: ["a", "b"], grouped: true, opened: "all", many: null };
    const query = toSettingsQuery(state);
    expect(query).toEqual({ link: ["a", "b"], grouped: "1", opened: "*", many: "all" });
    expect(parseSettings(query as never)).toEqual(state);
  });

  it("have no link beside a chosen topic, nor one of a single topic, and no groups while a topic is pinned", () => {
    expect(parseSettings({ link: ["a", "b"], sel: "c" }).link).toBeNull();
    expect([parseSettings({ link: "a" }).link, parseSettings({ link: ["a", "a"] }).link]).toEqual([null, null]);
    expect(parseSettings({ grouped: "1", pin: "a" }).grouped).toBe(false);
  });

  it("open what an older address pinned, at the steps it gave, and pass over what is gone from the page", () => {
    expect(parseSettings({ pin: ["a", "b"], hops: "2", open: ["a"], paper: "x" })).toEqual({ ...defaults(), pins: ["a", "b"], hops: "2" });
  });

  it("read a bad value as the default, so any URL is some state", () => {
    expect(
      parseSettings({ origins: "nowhere", edges: "", groups: "0", inflation: "x", ask: "everything", hops: "9", pin: ["a", "a", ""], papers: "-1", many: "few", names: "no", q: [null] }),
    ).toEqual({ ...defaults(), pins: ["a"] });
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
