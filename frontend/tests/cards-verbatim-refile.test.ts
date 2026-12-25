import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { acceptSources } from "@/api/sources";
import { getVerbatimCards, refileVerbatim } from "@/api/verbatim";
import { BEHIND, CHANGED } from "@/cards/verbatim/shared";

import { DRAFT } from "./sources-data";
import { button, click, opened, tearDown, text } from "./sources-dom";
import { by, CARDS, verbatim } from "./verbatim-data";
import { alert, BUSY, card, openCard, report, setUpVerbatim, toast } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const RUNNING = "A full verbatim run is in progress; accept again when it ends.";
const always = (fields: Partial<VerbatimCardsPayload> = {}) => vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim(fields));
const accept = async (id: string) => click(button(await openCard(id), "Accept"));
const said = (id: string) => card(id).querySelector("[role=alert]") && text(card(id).querySelector("[role=alert]"));
const lacking = () => by("bare", { needs_refile: true });

describe("an accept of a passage the draft holds twice", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  const twin = (line: number, section: string, fields: Partial<VerbatimCard> = {}): VerbatimCard => ({ ...CARDS[1]!, line, agenda_ids: [`a-${section}`], ...fields });
  const at = (line: number) => document.querySelector<HTMLElement>(`[data-verbatim-card^="bare:${line}:"]`)!;

  async function acceptedAt(line: number, before: VerbatimCard[], after: VerbatimCard[]): Promise<void> {
    always({ cards: before });
    await opened();
    if (at(line).querySelector("[data-row-toggle]")!.getAttribute("aria-expanded") !== "true") await click(at(line).querySelector<HTMLElement>("[data-row-toggle]")!);
    always({ cards: after });
    await click(button(at(line), "Accept"));
  }

  it("accepts nothing when the chosen copy went and the other section's stayed", async () => {
    await acceptedAt(20, [twin(10, "one"), twin(20, "two", { needs_refile: true })], [twin(10, "one")]);
    expect(refileVerbatim).toHaveBeenCalledTimes(1);
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(CHANGED);
  });

  it("accepts the chosen copy where it moved to, not the other section's now at its line", async () => {
    await acceptedAt(20, [twin(10, "one"), twin(20, "two", { needs_refile: true })], [twin(20, "one"), twin(30, "two")]);
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["a-two"]);
    expect(text(toast())).toContain("line 30");
  });

  it("accepts two copies in one section together, wherever they moved to", async () => {
    await acceptedAt(20, [twin(10, "one"), twin(20, "one", { needs_refile: true })], [twin(18, "one"), twin(28, "one")]);
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["a-one"]);
  });
});

describe("an accept whose filed report falls behind again", () => {
  beforeEach(async () => {
    setUpVerbatim();
    always({ cards: lacking() });
    await opened();
  });
  afterEach(tearDown);

  it("re-files again when a save took the passage past its heading's filed line, then accepts it", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValueOnce(verbatim({ cards: by("bare", { line: 26, needs_refile: true }) }));
    always({ cards: by("bare", { line: 26 }) });
    await accept("bare");
    expect(refileVerbatim).toHaveBeenCalledTimes(2);
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["a-bare"]);
    expect(text(toast())).toContain("line 26");
  });

  it("says a run is in progress on the card where it is by the second re-file", async () => {
    vi.mocked(refileVerbatim).mockResolvedValueOnce().mockRejectedValueOnce(BUSY);
    always({ cards: by("bare", { line: 26, needs_refile: true }), scan_running: true });
    await accept("bare");
    expect(said("bare")).toBe(RUNNING);
  });

  it("re-files three times at most, then says the report is behind", async () => {
    await accept("bare");
    expect(refileVerbatim).toHaveBeenCalledTimes(3);
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(BEHIND);
  });
});

describe("the Verbatim report's notes", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("shows the core's notes, such as a one-time rebuild of the index", async () => {
    always({ notes: ["rebuilding the overlap index once"] });
    await opened();
    const lines = [...(await report()).querySelectorAll("[data-verbatim-report] p")].map((found) => text(found));
    expect(lines.at(-1)).toBe("rebuilding the overlap index once");
  });
});
