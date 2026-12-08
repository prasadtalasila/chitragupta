import { describe, expect, it } from "vitest";

import { labelOf } from "@/runs/labels";

describe("labelOf", () => {
  it.each([
    ["retrieval_calls", "Retrieval calls"],
    ["draft-path", "Draft path"],
    ["k", "K"],
    ["__x__", "X"],
  ])("labels %j as %j", (key, label) => {
    expect(labelOf(key)).toBe(label);
  });
});
