import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getPoints } from "@/api/skeleton";
import { usePointsStore } from "@/stores/points";

import { DRAFT, MISMATCH, NOTHING_LEFT, points } from "./skeleton-data";

vi.mock("@/api/skeleton", () => ({ getPoints: vi.fn() }));
const KEY = `chitragupta.headings.${DRAFT}`;

beforeEach(() => {
  setActivePinia(createPinia());
  localStorage.clear();
  vi.mocked(getPoints).mockReset().mockResolvedValue(points());
});

describe("the points of a draft", () => {
  it("counts what is left to settle, none before they are read", async () => {
    const store = usePointsStore();
    expect(store.toSettle(DRAFT)).toBe(0);
    await store.refresh(DRAFT);
    expect(store.toSettle(DRAFT)).toBe(7);
  });

  it("remembers in this browser which headings are left as they are, and asks again on demand", async () => {
    const store = usePointsStore();
    expect(store.isLeft(DRAFT, MISMATCH)).toBe(false);
    store.leave(DRAFT, MISMATCH);
    expect(JSON.parse(localStorage.getItem(KEY)!)).toEqual(["The age\nHow old"]);
    setActivePinia(createPinia());
    const again = usePointsStore();
    await again.refresh(DRAFT);
    expect([again.isLeft(DRAFT, MISMATCH), again.toSettle(DRAFT)]).toEqual([true, 6]);
    again.leave(DRAFT, MISMATCH, false);
    expect(again.toSettle(DRAFT)).toBe(7);
  });

  it.each(["not json", "{}", '[1, "The age\\nHow old"]'])("reads what it can of a stored list: %s", async (kept) => {
    localStorage.setItem(KEY, kept);
    const store = usePointsStore();
    await store.refresh(DRAFT);
    expect(store.toSettle(DRAFT)).toBe(kept.startsWith("[") ? 6 : 7);
  });

  it("keeps the points it has when a read fails, saying why, and takes only the latest answer", async () => {
    const store = usePointsStore();
    await store.refresh(DRAFT);
    vi.mocked(getPoints).mockRejectedValueOnce(new TypeError("network"));
    await store.refresh(DRAFT);
    expect(store.of(DRAFT)).toEqual({ points: points(), problem: expect.stringContaining("network") });
    let late!: (found: ReturnType<typeof points>) => void;
    vi.mocked(getPoints).mockReturnValueOnce(new Promise((done) => (late = done)));
    const first = store.refresh(DRAFT);
    vi.mocked(getPoints).mockResolvedValueOnce(points(NOTHING_LEFT));
    await store.refresh(DRAFT);
    late(points());
    await first;
    expect(store.toSettle(DRAFT)).toBe(0);
  });
});
