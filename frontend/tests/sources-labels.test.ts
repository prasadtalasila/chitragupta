import { describe, expect, it } from "vitest";

import { ageOf, entailment, passageSays, supportSays, took } from "@/cards/sources/labels";

import { CARDS } from "./sources-data";

const [supported, weak] = CARDS;
const support = { score: 0.42, same_passage: false, passage: null, passage_known: true, stale: false };

describe("what a Source card says", () => {
  it("says why it quotes no passage", () => {
    expect(passageSays(supported!)).toBeNull();
    expect(passageSays({ ...weak!, note: "no text was extracted" })).toBe("The source cannot be read: no text was extracted. See source opens the whole paper.");
    expect(passageSays({ ...weak!, passage: null })).toBe("No passage in this paper shares the sentence's key words, so See source opens the paper at its start.");
    expect(passageSays({ ...weak!, passage: { page: 3, text: null, digest: null, index: null, count: 4 } })).toBe("p. 3: a whole page, not a passage that can be quoted.");
    expect(passageSays({ ...weak!, passage: { ...weak!.passage!, index: null } })).toBe("The paper was re-parsed; this passage is no longer in it.");
  });

  it("gives a bare entailment number, and never one beside a passage it was not computed for", () => {
    expect(entailment(null)).toBe("support not run");
    expect(entailment({ ...support, stale: true, score: null })).toBe("support not run since this sentence changed");
    expect(entailment({ ...support, score: null })).toBe("not scored: no readable passage");
    expect(entailment({ ...support, passage_known: false })).toBe("entailment 0.42 · passage not recorded");
    expect(entailment(weak!.support)).toBe("entailment 0.88 · p. 6");
    expect(entailment(supported!.support)).toBe("entailment 0.91");
    expect(supportSays(null)).toBeNull();
    expect(supportSays({ ...support, stale: true })).toBeNull();
    expect(supportSays({ ...support, score: null })).toBeNull();
    expect(supportSays(supported!.support)).toBeNull();
    expect(supportSays({ ...support, passage_known: false })).toBe("The support report does not record which passage its 0.42 is for. Run support again to see.");
    expect(supportSays(weak!.support)).toBe("The 0.88 is for a different passage, on p. 6, which the entailment model chose.");
  });

  it("says how old the support report is and how long its run took", () => {
    const now = Date.parse("2026-12-16T12:00:00Z");
    expect(ageOf("2026-12-16T11:45:00Z", now)).toBe("15 min old");
    expect(ageOf("2026-12-16T13:00:00Z", now)).toBe("0 min old");
    expect(ageOf("2026-12-16T07:00:00Z", now)).toBe("5 h old");
    expect(ageOf("2026-12-15T10:00:00Z", now)).toBe("1 day old");
    expect(ageOf("2026-12-14T12:00:00Z", now)).toBe("2 days old");
    expect(took(460)).toBe("7 min 40 s");
    expect(took(42.4)).toBe("42 s");
  });
});
