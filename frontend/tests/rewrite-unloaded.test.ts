import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { bar, CHAPTER, names, opened, select, setUp, tearDown } from "./rewrite-dom";

vi.mock("@/cards/rewrite/RewriteBar.vue", () => {
  throw new Error("the chunk did not load");
});

beforeEach(setUp);
afterEach(tearDown);

it("opens the bar with Copy and Move alone when the rewrite part did not load, and none on a LaTeX draft", async () => {
  await opened();
  await select("ends here");
  expect(names(bar())).toEqual(["Copy to…", "Move to…"]);
  expect(bar()!.querySelector('[aria-hidden="true"]:not([data-bar-spare])')).toBeNull();
  tearDown();
  await opened("edit", { draft: CHAPTER });
  await select("ends here");
  expect(bar()).toBeNull();
});
