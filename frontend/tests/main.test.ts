import { flushPromises } from "@vue/test-utils";
import { expect, it, vi } from "vitest";

import { STORAGE_KEY } from "@/api/client";
import { THEME_KEY } from "@/stores/theme";

import { sse, stubResizeObserver } from "./helpers";

it("sets the theme and takes the token before routing, then mounts the shell on the hash route", async () => {
  stubResizeObserver();
  document.body.innerHTML = '<div id="app"></div>';
  localStorage.setItem(THEME_KEY, "dark");
  window.location.hash = "#token=abc";
  const session = { kind: "session", seq: 1, agent: null, session_id: null, harness: "claude", scope: "read", state: "idle", resumed: false, resume: null, binding: null, background: false };
  const fetcher = vi.fn<(path: string, init?: RequestInit) => Promise<unknown>>(async (path) =>
    path === "/api/status"
      ? { ok: true, status: 200, json: () => Promise.resolve({ project: "demo", version: "7.0.0", min_passage_chars: 0 }) }
      : { ok: true, status: 200, body: new ReadableStream({ start: (open) => open.enqueue(new TextEncoder().encode(sse(session))) }) },
  );
  vi.stubGlobal("fetch", fetcher);

  await import("@/main");
  await vi.dynamicImportSettled();
  await flushPromises();

  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(window.sessionStorage.getItem(STORAGE_KEY)).toBe("abc");
  expect(window.location.hash).toBe("#/");
  expect(fetcher.mock.calls[0]?.[1]).toMatchObject({ headers: { Authorization: "Bearer abc" } });
  expect(document.querySelector("header a")?.getAttribute("title")).toBe("Home · demo · v7.0.0");
  expect(document.querySelector("main")).not.toBeNull();
  expect(fetcher.mock.calls.map(([path]) => path).sort()).toEqual(["/api/agent/session", "/api/corpus/ledger", "/api/draft/dossier/list", "/api/draft/dossier/status?all=true", "/api/draft/spec/status?all=true", "/api/jobs/current", "/api/review/index", "/api/status"]);
  expect(document.querySelector('[data-pane="agent"]')?.textContent).toContain("It asks you before it writes anything but a reader report.");
});
