import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";

import { part, pass, preview } from "./cite-preview-dom";
import { answering, begin, editor, end, held, saveNow, shownIn, SURVEY } from "./cite-views-dom";
import { mouse } from "./cited-grid";
import { answer, ledgerAnswer, SYNC } from "./corpus-data";
import { OPENED, SAVED } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

beforeEach(() => begin());
afterEach(end);

const HERE = "shadows [@sample_dt_overview_2024";

async function rest(text = HERE, into = HERE.length - 1): Promise<void> {
  const { view, on } = editor();
  mouse(view, "mouseleave", [0, 0]);
  await pass(200);
  mouse(view, "mousemove", on(text, into));
  await pass(350);
}

function serving(over: (path: string, init?: RequestInit) => Promise<unknown> | null): void {
  const served = vi.mocked(fetch).getMockImplementation()! as (path: string, init?: RequestInit) => Promise<Response>;
  vi.mocked(fetch).mockImplementation(((path: string, init?: RequestInit) => over(path, init) ?? served(path, init)) as typeof fetch);
}

describe("the citekeys as Edit view's text changes hands", () => {
  it("are known once the ledger's keys load, though the cards were read before", async () => {
    const ledger = held();
    serving((path) => (path.startsWith("/api/corpus/") ? ledger.promise.then(() => answer(ledgerAnswer(path))) : null));
    await shownIn("edit");
    editor().insert(0, `New [@${SYNC}].\n\n`);
    await rest(`@${SYNC}`, 1);
    expect(preview()).toBeNull();
    ledger.resolve();
    await pass(0);
    await rest(`@${SYNC}`, 1);
    expect(part("says")).toBe("Not checked yet: save to check this citation.");
  });

  it("are placed in the text on disk after Discard mine, from cards read before it", async () => {
    const moved = "a".repeat(64);
    const mine = "Another opening.\n\n";
    let theirs = false;
    serving((path) => {
      if (path === "/api/draft/text") {
        theirs = true;
        return answer({ refusal: { reason: "conflict", message: "The draft changed on disk since you opened it.", exit_code: 1 } }, 409);
      }
      if (!path.startsWith("/api/draft/text?")) return null;
      return answer(theirs ? { draft: SURVEY.draft, text: SURVEY.text, expect: moved } : { draft: SURVEY.draft, text: mine + SURVEY.text, expect: OPENED });
    });
    await shownIn("edit", SURVEY, { fingerprint: moved });
    await rest();
    expect(preview()).toBeNull();
    saveNow();
    await pass(0);
    [...document.querySelectorAll<HTMLElement>("[data-moved] button")].find((found) => found.textContent!.trim() === "Discard mine")!.click();
    await pass(0);
    await rest();
    expect(part("says")).toBe("Evidence for citation 1.");
  });

  it("show no passage in unsaved text kept from before, until it is saved and checked", async () => {
    buffers.set(bufferKey(SURVEY.draft, null), { text: SURVEY.text, expect: OPENED });
    await shownIn("edit");
    await rest();
    expect(part("says")).toBe("Not checked yet: save to check this citation.");
    answering(SURVEY, { fingerprint: SAVED });
    saveNow();
    await pass(0);
    await pass(0);
    await rest();
    expect(part("says")).toBe("Evidence for citation 1.");
  });
});
