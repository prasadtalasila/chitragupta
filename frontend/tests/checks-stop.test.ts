import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useCheckRuns } from "@/checks/runs";
import { useShellStore } from "@/stores/shell";

import { answer } from "./corpus-data";
import { check, checksAt, checksOf, find, press, row, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const HALTED = "Stopped before it finished; its report is as it was.";

// The write is held until the stop arrives, then refused as the server refuses a stopped run.
function stoppable(fetcher: Awaited<ReturnType<typeof checksAt>>["fetcher"], route: string): void {
  const passed = fetcher.getMockImplementation() as unknown as (path: string, init?: RequestInit) => Promise<Response>;
  let stop: () => void = () => undefined;
  const halted = new Promise<void>((done) => (stop = done));
  fetcher.mockImplementation(((path: string, init?: RequestInit) => {
    if (path === "/api/review/stop") {
      stop();
      return Promise.resolve(answer({ stopped: true }));
    }
    return path === route ? halted.then(() => answer({ refusal: { reason: "stopped", message: HALTED, exit_code: 1 } }, 409)) : passed(path, init);
  }) as never);
}

describe("Stop", () => {
  it("stops the one check running, and says stopped rather than failed", async () => {
    const { fetcher, bodies } = await checksAt(observer, {}, "&check=uncited");
    stoppable(fetcher, "/api/review/uncited/write");
    expect(document.querySelector("[data-check-stop]")).toBeNull();
    await press("[data-check-run]");
    await press("[data-check-stop]");
    await vi.waitFor(() => expect(document.querySelector("[data-check-stop]")).toBeNull());
    expect(bodies("/api/review/stop")).toEqual([{ draft: DRAFT, aid: "uncited" }]);
    expect([document.querySelector("[data-check-detail] [role=alert]"), words(row("uncited")), useShellStore().said]).toEqual([null, "Uncited", "Stopped"]);
    expect(words(find("[data-check-said]"))).toBe("The uncited result.");
  });

  it("ends the check under way with Run all, and starts no other", async () => {
    const checks = [check("provenance"), check("quotation")];
    const { fetcher, bodies } = await checksAt(observer, { checks }, "&check=quotation");
    stoppable(fetcher, "/api/review/provenance");
    await press("[data-checks-all]");
    await press("[data-checks-all]");
    await vi.waitFor(() => expect(useShellStore().said).toBe("Stopped"));
    expect(bodies("/api/review/stop")).toEqual([{ draft: DRAFT, aid: "provenance" }]);
    expect(bodies("/api/review/quotation/write")).toEqual([]);
    expect(document.querySelector("[data-check-detail] [role=alert]")).toBeNull();
  });

  it("drops a re-file that was waiting for the stopped run", async () => {
    await checksAt(observer, {}, "&check=uncited");
    const store = useCheckRuns();
    Object.assign(store.of(DRAFT), { running: "uncited", pending: { aid: "authorship", run: "POST /api/review/authorship/write", body: {} } });
    store.stop(DRAFT);
    expect(store.of(DRAFT).pending).toBeNull();
  });

  it("says why when the stop itself fails", async () => {
    const { fetcher } = await checksAt(observer, { checks: checksOf() }, "&check=uncited");
    const passed = fetcher.getMockImplementation() as unknown as (path: string, init?: RequestInit) => Promise<Response>;
    fetcher.mockImplementation(((path: string, init?: RequestInit) => {
      if (path === "/api/review/stop") return Promise.resolve(answer({ detail: "boom" }, 500));
      return path === "/api/review/uncited/write" ? new Promise<Response>(() => undefined) : passed(path, init);
    }) as never);
    await press("[data-check-run]");
    await press("[data-check-stop]");
    await vi.waitFor(() => expect(words(find("[data-check-detail] [role=alert]"))).toContain("500"));
  });
});
