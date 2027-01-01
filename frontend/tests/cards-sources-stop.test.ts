import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { runSupport } from "@/api/sources";
import { stopCheck } from "@/api/stop";

import { DRAFT } from "./sources-data";
import { button, click, deferred, opened, section, setUp, tearDown, text } from "./sources-dom";

vi.mock("@/api/stop", () => ({ stopCheck: vi.fn() }));
vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const report = async () => (await section("Sources")).querySelector<HTMLElement>("[data-sources-report]")!;
const alert = () => document.querySelector("[data-sources-messages] [role=alert]");
const HALTED = new client.Refusal("stopped", "", { reason: "stopped", message: "Stopped before it finished; its report is as it was.", exit_code: 1 });

async function runSupportNow(): Promise<void> {
  await click(button(await report(), "Run support…"));
  await click(document.querySelector<HTMLElement>("[data-run-support-go]")!);
}

describe("Stop beside a support run", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("stops the run, and says nothing failed", async () => {
    const pending = deferred();
    vi.mocked(runSupport).mockReturnValueOnce(pending.promise);
    vi.mocked(stopCheck).mockImplementationOnce(async () => pending.fail(HALTED));
    await opened();
    await runSupportNow();
    await click(button(await report(), "Stop"));
    expect(stopCheck).toHaveBeenCalledWith(DRAFT, "support");
    expect(text(await report())).not.toContain("running");
    expect(alert()).toBeNull();
  });

  it("says why when the stop fails", async () => {
    vi.mocked(runSupport).mockReturnValueOnce(deferred().promise);
    vi.mocked(stopCheck).mockRejectedValueOnce(new client.Refusal("no answer"));
    await opened();
    await runSupportNow();
    await click(button(await report(), "Stop"));
    expect(text(alert())).toBe("The server is not answering.");
  });
});
