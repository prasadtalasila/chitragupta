import { describe, expect, it } from "vitest";

import { settle } from "./landing-dom";
import { preferencesServer, PROTECTED, RULE, UTILIZE, WORDS, WRITE } from "./preferences-data";
import { asPerson, dialog, done, leftOut, LIST, named, open, opened, panel, pieces, question, REFUSED, REMOVE, reported, rows, save, STYLE, type, underlined, WORDY } from "./preferences-dom";
import { chip, click, deferred, text } from "./sources-dom";

describe("the style preferences in force", () => {
  asPerson();

  it("shows the held findings again on Undo without another style run", async () => {
    const server = preferencesServer();
    await opened();
    await click(named(question()!, "Yes"));
    const runs = server.asked(STYLE);
    await click(named(done()!, "Undo"));
    expect(server.sent(REMOVE)).toEqual([{ id: UTILIZE.id }]);
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(underlined()).toContain("utilize");
    expect(panel()).toBeNull();
    expect(server.asked(STYLE)).toBe(runs);
    expect(document.activeElement?.hasAttribute("data-cards-filters-toggle")).toBe(true);
  });

  it("runs the style check again after Undo when one already under way may have left the findings out", async () => {
    const server = preferencesServer();
    await opened();
    await click(named(question()!, "Yes"));
    const all = server.state.findings;
    leftOut(server);
    const slow = deferred();
    const late = (fetch as unknown as (path: string) => Promise<unknown>)(`${STYLE}?`);
    server.state.plans[STYLE] = () => slow.promise.then(() => late);
    server.state.plans[LIST] = () => new Promise(() => undefined);
    await save();
    delete server.state.plans[STYLE];
    reported(server, all);
    await click(named(done()!, "Undo"));
    slow.done();
    await settle();
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(panel()).toBeNull();
  });

  it("lists the preferences in force, and removes one, running the check again for what it had left out", async () => {
    const server = preferencesServer({ proposals: [], preferences: [WORDS, WRITE] });
    const all = server.state.findings;
    leftOut(server);
    await opened();
    expect(document.querySelector(WORDY)).toBeNull();
    expect(text(panel())).toBe("1 style finding not shown Preferences (2)");
    await open();
    expect(rows().map(pieces)).toEqual([
      "Not reported: “utilize” Wordiness · 5 dismissals in 2 drafts · 2026-12-24 Remove",
      "Write “comprises”, not “is comprised of” ComprisedOf · 6 fixes in 2 drafts · 2026-12-24 Remove",
    ]);
    reported(server, all);
    await click(named(rows()[0]!, "Remove"));
    await settle();
    expect(rows()).toHaveLength(1);
    expect(document.activeElement).toBe(named(rows()[0]!, "Remove"));
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(server.asked(STYLE)).toBe(2);
    await click(named(dialog()!, "Close"));
    expect(document.activeElement).toBe(document.querySelector("[data-open-preferences]"));
  });

  it("says to save first when the findings left out cannot be read for unsaved changes", async () => {
    const server = preferencesServer({ proposals: [], preferences: [WRITE, WORDS] });
    leftOut(server);
    await opened();
    await type("More.");
    await open();
    await click(named(rows()[1]!, "Remove"));
    expect(server.asked(STYLE)).toBe(1);
    expect(text(dialog()!.querySelector('[role="status"]'))).toBe("Save to see its findings again.");
    expect(document.activeElement).toBe(named(rows()[0]!, "Remove"));
    await click(named(dialog()!, "Close"));
    expect(text(done())).toBe("Save to see its findings again.");
  });

  it("focuses that line after an Undo with unsaved changes", async () => {
    const server = preferencesServer();
    await opened();
    await click(named(question()!, "Yes"));
    server.state.plans[LIST] = () => new Promise(() => undefined);
    leftOut(server);
    await save();
    await settle();
    await type("More.");
    await click(named(done()!, "Undo"));
    expect(text(done())).toBe("Save to see its findings again.");
    expect(document.activeElement).toBe(done());
  });

  it("removes the last preference with no other run: a written one hides nothing, nor does one its whole rule still covers", async () => {
    const server = preferencesServer({ proposals: [], preferences: [WORDS, RULE, WRITE] });
    leftOut(server);
    server.state.silenced = 2;
    await opened();
    expect(text(panel())).toContain("2 style findings not shown");
    await open();
    await click(named(rows()[0]!, "Remove"));
    await click(named(rows()[1]!, "Remove"));
    expect(server.asked(STYLE)).toBe(1);
    await click(named(rows()[0]!, "Remove"));
    expect(server.asked(STYLE)).toBe(2);
    expect(text(dialog())).toContain("No preference is in force.");
    expect(document.activeElement?.textContent!.trim()).toBe("No preference is in force.");
    reported(server, server.state.findings);
    await click(named(dialog()!, "Close"));
    expect(document.activeElement?.hasAttribute("data-cards-filters-toggle")).toBe(true);
  });

  it("keeps a dismissed finding listed after Yes, and a restored one hidden", async () => {
    preferencesServer();
    await opened();
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await settle();
    await click(named(question()!, "Yes"));
    await chip("dismissed", "Style");
    expect(document.querySelector(WORDY)).not.toBeNull();
    await click(named(document.querySelector(WORDY)!, "Restore"));
    await settle();
    await chip("all", "Style");
    expect(document.querySelector(WORDY)).toBeNull();
    expect(underlined()).not.toContain("utilize");
    expect(text(panel())).toContain("1 style finding not shown");
  });

  it("says why on the row whose Remove is refused, and beside a refused Undo", async () => {
    preferencesServer({ preferences: [WRITE], plans: { [REMOVE]: REFUSED } });
    await opened();
    await click(named(question()!, "Yes"));
    await click(named(done()!, "Undo"));
    expect(text(panel()!.querySelector('[role="alert"]'))).toBe("Another command holds the preferences.");
    await open();
    await click(named(rows()[0]!, "Remove"));
    expect(text(rows()[0]!.querySelector('[role="alert"]'))).toBe("Another command holds the preferences.");
    expect(rows()[1]!.querySelector('[role="alert"]')).toBeNull();
    expect(panel()!.querySelector('[role="alert"]')).toBeNull();
  });

  it("says nothing of a style run that failed once another had begun", async () => {
    const server = preferencesServer({ proposals: [], preferences: [WORDS] });
    const all = server.state.findings;
    leftOut(server);
    await opened();
    const slow = deferred();
    server.state.plans[STYLE] = () => slow.promise as Promise<unknown>;
    await save();
    delete server.state.plans[STYLE];
    reported(server, all);
    await open();
    await click(named(rows()[0]!, "Remove"));
    slow.fail(new TypeError("network"));
    await settle();
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(document.body.textContent).not.toContain("draft style could not run");
  });

  it("runs the check again after Undo though a finding is still held, when the last run left any out", async () => {
    const server = preferencesServer({ preferences: [WRITE] });
    server.state.silenced = 1;
    await opened();
    await click(named(question()!, "Yes"));
    await click(named(done()!, "Undo"));
    expect(server.asked(STYLE)).toBe(2);
  });

  it("runs nothing again for a silence that had no effect", async () => {
    const server = preferencesServer({ proposals: [], preferences: [PROTECTED, WORDS] });
    leftOut(server);
    await opened();
    await open();
    await click(named(rows()[0]!, "Remove"));
    expect(server.asked(STYLE)).toBe(1);
  });

  async function closedBeforeAnswer(preferences: (typeof WORDS)[]) {
    const removed = deferred();
    const server = preferencesServer({ proposals: [], preferences });
    server.answersAfter(REMOVE, removed.promise, WORDS.id);
    await opened();
    await open();
    await click(named(rows()[0]!, "Remove"));
    await click(named(dialog()!, "Close"));
    removed.done();
    await settle();
  }

  it("keeps the focus on the list's link when the dialog closed before Remove answered", async () => {
    await closedBeforeAnswer([WORDS, WRITE]);
    expect(text(panel())).toContain("Preferences (1)");
    expect(document.activeElement).toBe(document.querySelector("[data-open-preferences]"));
  });

  it("moves it to Filters when that Remove took the link away", async () => {
    await closedBeforeAnswer([WORDS]);
    expect(panel()).toBeNull();
    expect(document.activeElement?.hasAttribute("data-cards-filters-toggle")).toBe(true);
  });

  it("hides nothing for a silence the reports ignore, and lists it with Remove", async () => {
    preferencesServer({ proposals: [], preferences: [PROTECTED, WORDS] });
    await opened();
    expect(document.querySelector('[data-style-card="s.0001"]')).not.toBeNull();
    expect(document.querySelector(".cm-style-error")?.textContent).toBe("twin");
    expect(document.querySelector(WORDY)).toBeNull();
    expect(text(panel())).toBe("1 style finding not shown Preferences (2)");
    await open();
    expect(pieces(rows()[0]!)).toBe("No effect: Vale.Spelling is always reported Spelling · 5 dismissals in 2 drafts · 2026-12-24 Remove");
  });
});
