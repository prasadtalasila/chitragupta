import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getActivity } from "@/api/activity";
import { adoptToken } from "@/api/client";
import { useConsoleStore } from "@/stores/console";

import { payload, row } from "./activity-data";

let fetcher: ReturnType<typeof vi.fn>;

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
  fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve(payload([row()])) });
  vi.stubGlobal("fetch", fetcher);
});

afterEach(() => vi.unstubAllGlobals());

describe("the activity route", () => {
  it("sends only the filters that are set", async () => {
    await getActivity({ stale: false, limit: 50 });
    await getActivity({ since: "2026-11-01", draft: "dt", stale: true, limit: 5 });
    expect(fetcher.mock.calls.map(([url]) => String(url))).toEqual([
      "/api/review/activity?limit=50",
      "/api/review/activity?since=2026-11-01&draft=dt&stale=true&limit=5",
    ]);
  });

  it("logs one summary line to the console, not every report", async () => {
    await getActivity({ stale: false, limit: 50 });
    const [entry] = useConsoleStore().entries;
    expect(entry?.text).toBe("1 of 23 drafts · 4 with stale reviews · 1 failing the citation check");
  });
});
