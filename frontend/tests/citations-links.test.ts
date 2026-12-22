import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { click, prepare } from "./citations-fixture";
import { at, chips, choose, control, named, open, openPanel, panel, press, tick, type } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

const linked = (label: string) => control(label).textContent!.includes("set by a link");

describe("the filters panel, opened on a link", () => {
  it("sets each control from a link, whatever the case of its value", async () => {
    await open(at("work_type:REVIEW", "work_type:Unknown", "year:2017", "fwci:..5", "cited_by_count:10..", "retracted:No", "matched:unknown", "title:Twin", "doi:known"));
    await openPanel();
    expect([tick("Work type", "review").checked, tick("Work type", "article").checked, tick("Work type", "unknown").checked]).toEqual([true, false, true]);
    expect([named("Year from").value, named("Year to").value]).toEqual(["2017", "2017"]);
    expect([named("Fwci from").value, named("Fwci to").value]).toEqual(["", "5"]);
    expect([named("Cited by count from").value, named("Cited by count to").value]).toEqual(["10", ""]);
    expect(control("Retracted").querySelector("select")!.value).toBe("false");
    expect(control("Matched").querySelector("select")!.value).toBe("unknown");
    expect(named("Title contains").value).toBe("Twin");
    expect(named<HTMLSelectElement>("Doi: any, known or unknown").value).toBe("known");
    expect(panel()!.textContent).not.toContain("set by a link");
    expect(chips()).toEqual(["Year: 2017", "Cited by count: ≥ 10", "Fwci: ≤ 5", "Retracted: no", "Work type: REVIEW or unknown", "Title: Twin", "Doi: known", "Matched: unknown"]);
  });

  it("says a filter its control cannot show was set by a link, and replaces it on a change", async () => {
    const { citations } = await open(at("work_type:article", "work_type:poster", "year:1..2", "year:4..5", "fwci:1_0", "retracted:known", "title:a", "title:b"));
    await openPanel();
    expect(["Work type", "Year", "Fwci", "Retracted", "Title", "Kind"].map(linked)).toEqual([true, true, true, true, true, false]);
    expect(chips()).toEqual(["Year: 1 to 2 or 4 to 5", "Fwci: 1_0", "Retracted: known", "Work type: article or poster", "Title: a or b"]);
    await click(tick("Work type", "review"));
    type(named("Year from"), "9");
    await press(named("Year from"), "Enter");
    await choose(control("Retracted").querySelector("select")!, "");
    type(named("Title contains"), "c");
    await press(named("Title contains"), "Enter");
    expect(citations.settings.filters).toEqual(["fwci:1_0", "work_type:article", "work_type:review", "year:9..", "title:c"]);
  });

  it("says a filter with no value or no colon was set by a link, and replaces it on a change", async () => {
    const { citations } = await open(at("work_type", "year", "retracted", "title:", "doi"));
    await openPanel();
    expect(["Work type", "Year", "Retracted", "Title", "Doi"].map(linked)).toEqual([true, true, true, true, true]);
    await click(tick("Work type", "review"));
    type(named("Year from"), "9");
    await press(named("Year from"), "Enter");
    await choose(control("Retracted").querySelector("select")!, "true");
    await choose(named<HTMLSelectElement>("Title: any, known or unknown"), "");
    type(named("Doi contains"), "10.");
    await press(named("Doi contains"), "Enter");
    expect(citations.settings.filters).toEqual(["work_type:review", "year:9..", "retracted:true", "doi:10."]);
    expect(["Work type", "Year", "Retracted", "Title", "Doi"].map(linked)).toEqual([false, false, false, false, false]);
  });

  it("leaves a filter set by a link alone when its control is only visited", async () => {
    const { citations, server } = await open(at("year:1..2", "year:4..5"));
    await openPanel();
    const asked = server.asks().length;
    named("Year from").dispatchEvent(new FocusEvent("blur"));
    await press(named("Year from"), "Enter");
    expect(citations.settings.filters).toEqual(["year:1..2", "year:4..5"]);
    expect(server.asks()).toHaveLength(asked);
  });

  it("shows no answer for a boolean given two of them, or a word that is none", async () => {
    await open(at("retracted:yes", "retracted:no", "matched:maybe"));
    await openPanel();
    expect(["Retracted", "Matched"].map((label) => [linked(label), control(label).querySelector("select")!.selectedIndex])).toEqual([[true, -1], [true, -1]]);
    expect(chips()).toEqual(["Retracted: yes or no", "Matched: maybe"]);
  });
});
