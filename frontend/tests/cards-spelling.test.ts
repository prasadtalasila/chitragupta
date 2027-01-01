import { undo } from "@codemirror/commands";
import { describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { answer } from "./corpus-data";
import { settle } from "./landing-dom";
import { card, idle, live, LIVE, open, opened, server, TEXT, type, typing, underlined } from "./spelling-dom";
import { button, view } from "./style-dom";
import { ENVELOPE, style } from "./style-cards-data";

describe("a spelling finding's card", () => {
  typing();

  it("fetches suggestions when opened, and a pick replaces only that word, which Undo puts back", async () => {
    const { fetcher } = server();
    await opened();
    const asked = () => fetcher.mock.calls.filter(([path]) => path.startsWith("/api/draft/style/suggest?"));
    expect(asked()).toHaveLength(0);
    await open("r.1");
    await vi.waitFor(() => expect(button(card("r.1"), "receive")).toBeDefined());
    expect(asked()[0]![0]).toContain("word=recieve");
    button(card("r.1"), "receive")!.click();
    await settle();
    expect(view().state.doc.toString()).toBe(TEXT.replace("recieve", "receive"));
    expect(underlined()).not.toContain("receive");
    undo(view());
    await settle();
    expect(view().state.doc.toString()).toBe(TEXT);
  });

  it("asks for nothing on a card that is open by itself, until the author presses Suggest corrections", async () => {
    const alone = [live("r.1", "recieve", 2, 4)];
    const { fetcher } = server({ styled: () => answer(style([])), live: () => answer({ ...LIVE, findings: alone }) });
    const asked = () => fetcher.mock.calls.filter(([path]) => path.startsWith("/api/draft/style/suggest?"));
    await opened();
    await type("\n");
    await idle();
    expect(card("r.1").querySelector("[data-row-toggle]")!.getAttribute("aria-expanded")).toBe("true");
    expect(asked()).toHaveLength(0);
    expect(card("r.1").textContent).not.toContain("No suggestion.");
    button(card("r.1"), "Suggest corrections")!.click();
    await vi.waitFor(() => expect(button(card("r.1"), "receive")).toBeDefined());
    expect(asked()).toHaveLength(1);
    expect(button(card("r.1"), "Suggest corrections")).toBeUndefined();
  });

  it("asks once for a word two open cards share, as the server drops a second identical call", async () => {
    const answers: ((value: unknown) => void)[] = [];
    const twice = [live("r.1", "recieve", 2, 4), live("r.2", "recieve", 3, 1)];
    const { fetcher } = server({ live: () => answer({ ...LIVE, findings: twice }), suggest: () => new Promise((resolve) => answers.push(resolve)) });
    await opened();
    await type("\n");
    await idle();
    await open("r.1");
    await open("r.2");
    expect(fetcher.mock.calls.filter(([path]) => path.startsWith("/api/draft/style/suggest?"))).toHaveLength(1);
    answers[0]!(await answer({ ...ENVELOPE, verb: "draft style suggest", word: "recieve", suggestions: ["receive"] }));
    await vi.waitFor(() => expect([button(card("r.1"), "receive"), button(card("r.2"), "receive")]).not.toContain(undefined));
  });

  it("says when there is no suggestion, or they cannot be read", async () => {
    server({ suggest: () => answer({ ...ENVELOPE, verb: "draft style suggest", word: "recieve", suggestions: [] }) });
    await opened();
    await open("r.1");
    await vi.waitFor(() => expect(card("r.1").textContent).toContain("No suggestion."));
    expect(button(card("r.1"), "Edit here")).toBeDefined();
    unmountAll();
    server({ suggest: () => answer({ detail: "boom" }, 500) });
    await opened();
    await open("r.1");
    await vi.waitFor(() => expect(card("r.1").textContent).toContain("Suggestions could not be read:"));
  });

  it("adds the word to the dictionary through the confirmation, then checks the text again", async () => {
    let added = false;
    const { calls, fetcher } = server({ live: () => answer({ ...LIVE, findings: added ? [] : LIVE.findings }) });
    await opened();
    await open("r.1");
    added = true;
    button(card("r.1"), "Add to dictionary")!.click();
    await vi.waitFor(() => expect(card("r.1")).toBeNull());
    expect(fetcher.mock.calls.map(([path]) => path)).toContain("/api/confirm");
    expect(calls()).toHaveLength(1);
    expect(underlined()).toEqual(["very"]);
  });

  it("says why a word could not be added", async () => {
    server({ add: () => answer({ detail: "boom" }, 500) });
    await opened();
    await open("r.1");
    button(card("r.1"), "Add to dictionary")!.click();
    await vi.waitFor(() => expect(card("r.1").querySelector("[role=alert]")).not.toBeNull());
  });

  it("checks again after the run in flight when a word is added meanwhile", async () => {
    const answers: ((value: unknown) => void)[] = [];
    const { calls } = server({ live: () => new Promise((resolve) => answers.push(resolve)) });
    await opened();
    await type("\n");
    await idle();
    await open("r.1");
    button(card("r.1"), "Add to dictionary")!.click();
    await settle();
    answers[0]!(await answer(LIVE));
    await vi.waitFor(() => expect(calls()).toHaveLength(2));
  });

  it("offers no Dismiss while the text is unsaved, and offers it again once saved", async () => {
    server();
    await opened();
    expect(button(card("r.1"), "Dismiss")!.disabled).toBe(false);
    button(card("r.1"), "Dismiss")!.click();
    await settle();
    await type("\n");
    expect(button(card("r.1"), "Dismiss")!.disabled).toBe(true);
    button(card("r.1"), "Cancel")!.click();
    await settle();
    expect(button(card("r.1"), "Dismiss here")!.disabled).toBe(true);
    expect(card("r.1").textContent).toContain("Save to dismiss it.");
    await idle();
    (card("r.1").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    expect(button(card("r.1"), "Dismiss")!.disabled).toBe(true);
    expect(button(card("w.1"), "Dismiss")!.disabled).toBe(false);
    button(document.body, "Save")!.click();
    await vi.waitFor(() => expect(button(card("r.1"), "Dismiss")!.disabled).toBe(false));
  });
});
