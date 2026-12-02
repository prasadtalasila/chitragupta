import { flushPromises } from "@vue/test-utils";
import { expect, it, vi } from "vitest";

import { STORAGE_KEY } from "@/api/client";
import { THEME_KEY } from "@/stores/theme";

import { stubResizeObserver } from "./helpers";

it("sets the theme and takes the token before routing, then mounts the shell on the hash route", async () => {
  stubResizeObserver();
  document.body.innerHTML = '<div id="app"></div>';
  localStorage.setItem(THEME_KEY, "dark");
  window.location.hash = "#token=abc";
  const fetcher = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: () => Promise.resolve({ project: "demo", version: "7.0.0" }),
  });
  vi.stubGlobal("fetch", fetcher);

  await import("@/main");
  await vi.dynamicImportSettled();
  await flushPromises();

  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(window.sessionStorage.getItem(STORAGE_KEY)).toBe("abc");
  expect(window.location.hash).toBe("#/");
  expect(fetcher.mock.calls[0]?.[1]).toMatchObject({ headers: { Authorization: "Bearer abc" } });
  expect(document.querySelector("header")?.textContent).toContain("demo");
  expect(document.querySelector("main")).not.toBeNull();
});
