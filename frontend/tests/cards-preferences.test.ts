import { describe, expect, it } from "vitest";

import DraftEditor from "@/editor/DraftEditor.vue";
import { useConsoleStore } from "@/stores/console";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { COMPRISES, inForce, preferencesServer, RULE, UTILIZE, WORDS } from "./preferences-data";
import { asPerson, ACCEPT, done, leftOut, LIST, LOADED, named, opened, panel, pieces, question, REFUSED, save, type, underlined, view, WORDY } from "./preferences-dom";
import { chip, click, deferred, text } from "./sources-dom";
import { DRAFT, TEXT } from "./style-cards-data";

describe("the style preferences above the cards", () => {
  asPerson();

  it("asks the server's first question, and lists its places with a reason where one was given", async () => {
    preferencesServer({ proposals: [UTILIZE, COMPRISES] });
    await opened();
    expect(pieces(question()!)).toBe("You dismissed “utilize” 5 times in 2 drafts. Stop reporting “utilize”? Yes Not now Show the 5 places");
    expect(document.querySelector("[data-open-preferences]")).toBeNull();
    const toggle = named(question()!, "Show the 5 places");
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    await click(toggle);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    expect(toggle.textContent!.trim()).toBe("Hide the places");
    const places = [...question()!.querySelectorAll("li")].map(pieces);
    expect(places).toHaveLength(5);
    expect(places.slice(0, 2)).toEqual(["dt-overview/survey 2026-12-22 “we utilize it…” house usage", "dt-overview/survey 2026-12-22 “they utilize it.”"]);
    await click(toggle);
    expect(question()!.querySelector("li")).toBeNull();
  });

  it("hides the finding's card and underline on Yes, leaves the unsaved text, and focuses the line that says so", async () => {
    const server = preferencesServer({ proposals: [UTILIZE, COMPRISES] });
    await opened();
    await type("More.");
    expect(underlined()).toContain("utilize");
    await click(named(question()!, "Yes"));
    expect(server.sent(ACCEPT)).toEqual([{ id: UTILIZE.id }]);
    expect(document.querySelector(WORDY)).toBeNull();
    expect(underlined()).not.toContain("utilize");
    expect(document.querySelectorAll(LOADED)).toHaveLength(3);
    expect(view().state.doc.toString()).toBe(`${TEXT}More.`);
    expect(text(done())).toBe("“utilize” is no longer reported. · Undo");
    expect(done()!.getAttribute("role")).toBe("status");
    expect(document.activeElement).toBe(done());
    expect(question()).toBeNull();
    expect(text(panel())).toContain("1 style finding not shown Preferences (1)");
    expect(useConsoleStore().entries.map(({ text: said, failed }) => [said, failed])).toEqual([["“utilize” is no longer reported.", false]]);
  });

  it("asks the next question only at the next read of the list", async () => {
    const server = preferencesServer({ proposals: [UTILIZE, COMPRISES] });
    await opened();
    await click(named(question()!, "Yes"));
    await settle();
    expect(question()).toBeNull();
    leftOut(server);
    await save();
    await settle();
    expect(done()).toBeNull();
    expect(text(question())).toContain(COMPRISES.asks);
    expect(text(panel())).toContain("1 style finding not shown");
  });

  it("puts a question off with Not now, moving the focus to Filters", async () => {
    const server = preferencesServer({ proposals: [UTILIZE, COMPRISES] });
    await opened();
    await click(named(question()!, "Not now"));
    expect(server.sent("/api/draft/preferences/decline")).toEqual([{ id: UTILIZE.id }]);
    expect(panel()).toBeNull();
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(document.activeElement?.hasAttribute("data-cards-filters-toggle")).toBe(true);
  });

  it("keeps the question open across a read that still proposes it", async () => {
    const server = preferencesServer();
    await opened();
    server.state.proposals = [COMPRISES, { ...UTILIZE, says: "You dismissed “utilize” 6 times in 2 drafts." }];
    await save();
    await settle();
    expect(text(question())).toContain("“utilize” 6 times");
  });

  it("hides a whole rule's findings, and a word's whatever its case and spaces", async () => {
    const spaced = inForce({ ...COMPRISES, id: "p0000004", kind: "silence" });
    preferencesServer({ proposals: [], preferences: [RULE, { ...spaced, match: "IS  Comprised of" }] });
    await opened();
    const cards = [...document.querySelectorAll("[data-style-card]")].map((found) => found.getAttribute("data-style-card"));
    expect(cards).toEqual(["s.0001", "d.0001"]);
    expect(text(panel())).toContain("2 style findings not shown Preferences (2)");
    expect([...document.querySelectorAll(".cm-style-warning")].map((found) => found.textContent)).toEqual(["Obviously"]);
    await click(named(document.querySelector('[data-style-card="s.0001"]')!, "Dismiss"));
    await click(named(document.querySelector('[data-style-card="s.0001"]')!, "Dismiss"));
    await settle();
    expect(document.querySelectorAll(LOADED)).toHaveLength(1);
    expect(text(panel())).toContain("2 style findings not shown Preferences (2)");
  });

  it("reads the list again after a dismissal and after a restore", async () => {
    const server = preferencesServer({ proposals: [] });
    await opened();
    expect(server.asked(LIST)).toBe(1);
    server.state.proposals = [UTILIZE];
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await settle();
    expect(server.asked(LIST)).toBe(2);
    expect(question()).not.toBeNull();
    server.state.proposals = [];
    await chip("dismissed", "Style");
    await click(named(document.querySelector(WORDY)!, "Restore"));
    await settle();
    expect(server.asked(LIST)).toBe(3);
    expect(question()).toBeNull();
  });

  it("reads nothing while Edit view is out of view, and shows nothing with Style off or for a dossier's file", async () => {
    const server = preferencesServer();
    await opened({ shown: false });
    expect([server.asked(LIST), panel()]).toEqual([0, null]);
    unmountAll();
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await settle();
    expect(server.asked(LIST)).toBe(0);
    unmountAll();
    await opened();
    expect(question()).not.toBeNull();
    await click(document.querySelector<HTMLElement>('[data-type-chip="Style"]')!);
    expect(panel()).toBeNull();
  });

  it("keeps the question and says why when an answer is refused", async () => {
    preferencesServer({ plans: { [ACCEPT]: REFUSED } });
    await opened();
    await click(named(question()!, "Yes"));
    expect(text(question())).toContain(UTILIZE.asks);
    expect(text(panel()!.querySelector('[role="alert"]'))).toBe("Another command holds the preferences.");
    expect(document.querySelector(WORDY)).not.toBeNull();
    expect(useConsoleStore().entries.map(({ failed }) => failed)).toEqual([true]);
  });

  it("shows why the list could not be read in place of the question, until a read answers", async () => {
    const server = preferencesServer({ plans: { [LIST]: REFUSED } });
    server.state.findings = [];
    await opened();
    expect(text(panel()!.querySelector('[role="alert"]'))).toBe("The style preferences could not be read: Another command holds the preferences.");
    expect(question()).toBeNull();
    delete server.state.plans[LIST];
    await save();
    await settle();
    expect(panel()!.querySelector('[role="alert"]')).toBeNull();
    expect(question()).not.toBeNull();
  });

  it("drops a read overtaken by an answer, and a second press while one is under way", async () => {
    const read = deferred();
    const write = deferred();
    const server = preferencesServer();
    await opened();
    const stale = (await (fetch as unknown as (path: string) => Promise<Response>)(LIST)).json();
    const asked = server.asked(LIST);
    server.state.plans[LIST] = () => read.promise.then(async () => answer(await stale));
    await save();
    expect(server.asked(LIST)).toBe(asked + 1);
    server.answersAfter(ACCEPT, write.promise, UTILIZE.id);
    const yes = named(question()!, "Yes");
    yes.click();
    yes.click();
    write.done();
    await settle();
    read.done();
    await settle();
    expect(question()).toBeNull();
    expect(text(done())).toContain(UTILIZE.done);
    expect(server.asked(LIST)).toBe(asked + 1);
    expect(server.asked(ACCEPT)).toBe(2);
  });

  it("ignores a failed read that a later one overtook", async () => {
    const read = deferred();
    const server = preferencesServer({ plans: { [LIST]: () => read.promise as Promise<unknown> } });
    await opened();
    delete server.state.plans[LIST];
    await save();
    await settle();
    read.fail(new TypeError("network"));
    await settle();
    expect(question()).not.toBeNull();
    expect(panel()!.querySelector('[role="alert"]')).toBeNull();
  });

  it("leaves a finding quiet whose dismissal answered after the Yes that hid it", async () => {
    const written = deferred();
    const server = preferencesServer();
    await opened();
    server.answersAfter("/api/draft/style/dismiss", written.promise);
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await click(named(document.querySelector(WORDY)!, "Dismiss"));
    await click(named(question()!, "Yes"));
    expect(text(panel())).toContain("1 style finding not shown");
    written.done();
    await settle();
    expect(text(panel())).toBe("Preferences (1)");
    expect(underlined()).not.toContain("utilize");
  });

  it("reads once an answer is written when a Save asked while it was", async () => {
    const written = deferred();
    const server = preferencesServer({ plans: { "/api/draft/preferences/decline": () => written.promise as Promise<unknown> } });
    await opened();
    await click(named(question()!, "Not now"));
    await save();
    await save();
    expect(server.asked(LIST)).toBe(1);
    server.state.proposals = [COMPRISES];
    written.fail(new TypeError("network"));
    await settle();
    expect(server.asked(LIST)).toBe(2);
    expect(text(question())).toContain(COMPRISES.asks);
  });

  it("shows the places of the next question on the first press", async () => {
    const server = preferencesServer({ proposals: [UTILIZE, COMPRISES] });
    await opened();
    await click(named(question()!, "Show the 5 places"));
    await click(named(question()!, "Yes"));
    leftOut(server);
    await save();
    await settle();
    await click(named(question()!, "Show the 6 places"));
    expect(question()!.querySelectorAll("li")).toHaveLength(6);
  });

  it("leaves the focus in the editor when the answer arrives after the person went there", async () => {
    const written = deferred();
    const server = preferencesServer();
    server.answersAfter(ACCEPT, written.promise, UTILIZE.id);
    await opened();
    const yes = named(question()!, "Yes");
    yes.focus();
    await click(yes);
    view().focus();
    written.done();
    await settle();
    expect(text(done())).toContain(UTILIZE.done);
    expect(document.activeElement).toBe(view().contentDOM);
  });

  it.each([
    ["strasse", "Straße"],
    ["gross", "GROẞ"],
    ["finding", "ﬁnding"],
    ["οδοσ", "ΟΔΟΣ"],
  ])("hides %s for %s, as the core compares them", async (held, match) => {
    const server = preferencesServer({ proposals: [], preferences: [{ ...WORDS, match: held }] });
    server.state.findings = server.state.findings.map((one) => (one.rule === WORDS.rule ? { ...one, match } : one));
    await opened();
    expect(document.querySelector(LOADED)).not.toBeNull();
    expect(document.querySelector(WORDY)).toBeNull();
  });
});
