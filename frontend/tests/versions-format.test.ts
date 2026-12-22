import { describe, expect, it } from "vitest";

import { applyTint } from "@/document/tint";
import { aboutOf, versionLine, whenOf } from "@/versions/format";

import { agentRun, versionEntry } from "./versions-data";

describe("the version line", () => {
  it("writes the day, the month's name, the year and the minute", () => {
    expect(whenOf("2026-01-05T07:09:59")).toBe("5 Jan 2026 07:09");
  });

  it("shows a stamp it cannot read as it came", () => {
    expect(whenOf("yesterday")).toBe("yesterday");
  });

  it("names a webapp turn by its harness, or says the harness is unknown", () => {
    expect(aboutOf(agentRun(4, "start", null))).toBe("start · webapp turn (claude-code)");
    expect(aboutOf({ ...agentRun(4, "end", null), harness: null })).toBe("end · webapp turn (unknown harness)");
  });

  it("leaves a plain snapshot with no label unexplained", () => {
    expect(aboutOf(versionEntry(7))).toBe("");
    expect(versionLine(versionEntry(7))).toBe("007 · 14 Dec 2026 10:05 · manual");
  });
});

describe("a range with no word in it", () => {
  it("wraps nothing", () => {
    const root = document.createElement("div");
    root.innerHTML = '<p data-line="1">a * b</p>';
    applyTint(root, [{ kind: "word", line: 1, text: "* --", title: "t", author: "agents", hue: 0 }], ["agents"]);
    expect(root.querySelector("mark")).toBeNull();
  });
});
