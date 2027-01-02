import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { stopCheck } from "@/api/stop";
import { runVerbatim } from "@/api/verbatim";

import { button, click, deferred, opened, tearDown, text } from "./sources-dom";
import { DRAFT } from "./sources-data";
import { alert, report, setUpVerbatim } from "./verbatim-dom";

vi.mock("@/api/stop", () => ({ stopCheck: vi.fn() }));
vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const HALTED = new client.Refusal("stopped", "", { reason: "stopped", message: "Stopped.", exit_code: 1 });
const run = async () => {
  await click(button(await report(), "Run verbatim…"));
  await click(document.querySelector<HTMLElement>("[data-run-verbatim-go]")!);
};

describe("Stop beside a verbatim run", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("stops the full run from beside it, and says nothing failed", async () => {
    await opened();
    const pending = deferred();
    vi.mocked(runVerbatim).mockReturnValueOnce(pending.promise);
    vi.mocked(stopCheck).mockImplementationOnce(async () => pending.fail(HALTED));
    await run();
    await click(button(await report(), "Stop"));
    expect(stopCheck).toHaveBeenCalledWith(DRAFT, "verbatim");
    expect(button(await report(), "Run verbatim…")).toBeDefined();
    expect(alert()).toBeNull();
  });

  it("says why when the stop of the full run fails", async () => {
    await opened();
    vi.mocked(runVerbatim).mockReturnValueOnce(deferred().promise);
    vi.mocked(stopCheck).mockRejectedValueOnce(new client.Refusal("no answer"));
    await run();
    await click(button(await report(), "Stop"));
    expect(text(document.body)).toContain("The server is not answering.");
  });
});
