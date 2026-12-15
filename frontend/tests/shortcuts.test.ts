import { describe, expect, it } from "vitest";

import { CARD_KEYS } from "@/cards/keys";
import { keysFor, match, platformOf, type Shortcut, SHORTCUTS } from "@/keys/shortcuts";

function press(init: Partial<KeyboardEvent>): KeyboardEvent {
  return { key: "", code: "", ctrlKey: false, shiftKey: false, altKey: false, metaKey: false, ...init } as KeyboardEvent;
}

const PANES = [
  ["focus-corpus", "Digit1", "!"],
  ["focus-paper", "Digit2", "@"],
  ["focus-agent", "Digit3", "#"],
] as const;

describe("SHORTCUTS", () => {
  it("lists #1261's table in its order, binding only what works, and no single character", () => {
    expect(SHORTCUTS.map((row) => row.keys)).toEqual([
      "Ctrl+K",
      "Ctrl+Shift+1",
      "Ctrl+Shift+2",
      "Ctrl+Shift+3",
      "Ctrl+Shift+8",
      "Ctrl+Shift+9",
      "Ctrl+Shift+0",
      "Ctrl+Shift+`",
      "Ctrl+Shift+E",
      "Double-click, or Enter on a block",
      "F1",
      "Ctrl+/",
      "Esc",
      "↑ ↓ Home End Enter",
      "F3 / Shift+F3",
      "Ctrl+Enter",
      "Ctrl+.",
      "↑",
      "← →",
      "Enter",
      "↑ ↓",
    ]);
    expect(SHORTCUTS.flatMap((row) => row.action ?? [])).toEqual([
      "search",
      "focus-corpus",
      "focus-paper",
      "focus-agent",
      "toggle-side",
      "toggle-agent",
      "home",
      "console",
      "mode",
      "help",
      "shortcuts",
      "escape",
      "step",
      "send",
      "stop",
      "recall",
    ]);
    for (const row of SHORTCUTS) {
      expect(row.keys).toBeTruthy();
      expect(row.description).toBeTruthy();
      expect(row.key === undefined || row.key.length > 1 || row.ctrl || row.primary).toBe(true);
    }
  });

  it("lists the passage list's keys as available, described for the Paper pane", () => {
    expect(SHORTCUTS.find((row) => row.keys === "↑ ↓ Home End Enter")).toEqual({
      keys: "↑ ↓ Home End Enter",
      description: "Move between the Paper pane's passages, and select the focused one",
    });
  });
});

describe("keysFor", () => {
  it("shows Cmd for a primary-modifier row on macOS only, and keeps Ctrl for the pane shortcuts", () => {
    const keys = (platform: "mac" | "other") => SHORTCUTS.map((row) => keysFor(row, platform));
    expect(keys("mac")).toContain("Cmd+K");
    expect(keys("mac")).toContain("Cmd+/");
    expect(keys("mac")).toContain("Cmd+Enter");
    expect(keys("mac")).toContain("Ctrl+Shift+3");
    expect(keys("other")).toEqual(SHORTCUTS.map((row) => row.keys));
  });
});

describe("match", () => {
  it.each(["mac", "other"] as const)("matches Ctrl+Shift+1/2/3 by code on %s, whatever the key", (platform) => {
    for (const [action, code, key] of PANES) {
      expect(match(press({ code, key, ctrlKey: true, shiftKey: true }), platform)).toBe(action);
    }
  });

  it("matches a Shift+1 whose key is ! on a US layout", () => {
    expect(match(press({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true }), "other")).toBe(
      "focus-corpus",
    );
  });

  it.each(["mac", "other"] as const)("keeps Ctrl for the pane shortcuts on %s, never Cmd", (platform) => {
    expect(match(press({ code: "Digit3", metaKey: true, shiftKey: true }), platform)).toBeNull();
    expect(match(press({ code: "Digit3", ctrlKey: true, metaKey: true, shiftKey: true }), platform)).toBeNull();
  });

  it.each(["mac", "other"] as const)("toggles the console with Ctrl+Shift+Backquote by code on %s, never Cmd", (platform) => {
    expect(match(press({ code: "Backquote", key: "~", ctrlKey: true, shiftKey: true }), platform)).toBe("console");
    expect(match(press({ code: "Backquote", key: "~", metaKey: true, shiftKey: true }), platform)).toBeNull();
    expect(keysFor(SHORTCUTS.find((row) => row.action === "console")!, platform)).toBe("Ctrl+Shift+`");
  });

  it.each(["mac", "other"] as const)("switches Read and Edit with Ctrl+Shift+E by code on %s, never Cmd", (platform) => {
    expect(match(press({ code: "KeyE", key: "E", ctrlKey: true, shiftKey: true }), platform)).toBe("mode");
    expect(match(press({ code: "KeyE", key: "e", ctrlKey: true }), platform)).toBeNull();
    expect(match(press({ code: "KeyE", key: "E", metaKey: true, shiftKey: true }), platform)).toBeNull();
    expect(keysFor(SHORTCUTS.find((row) => row.action === "mode")!, platform)).toBe("Ctrl+Shift+E");
  });

  it.each(["mac", "other"] as const)("goes home with Ctrl+Shift+0 by code on %s, never Cmd", (platform) => {
    expect(match(press({ code: "Digit0", key: ")", ctrlKey: true, shiftKey: true }), platform)).toBe("home");
    expect(match(press({ code: "Digit0", key: "=", ctrlKey: true, shiftKey: true }), platform)).toBe("home");
    expect(match(press({ code: "Digit0", key: "0", ctrlKey: true }), platform)).toBeNull();
    expect(match(press({ code: "Digit0", metaKey: true, shiftKey: true }), platform)).toBeNull();
    expect(keysFor(SHORTCUTS.find((row) => row.action === "home")!, platform)).toBe("Ctrl+Shift+0");
  });

  it("refuses a pane shortcut without Shift or with Alt", () => {
    expect(match(press({ code: "Digit1", ctrlKey: true }), "other")).toBeNull();
    expect(match(press({ code: "Digit1", ctrlKey: true, shiftKey: true, altKey: true }), "other")).toBeNull();
  });

  it.each(["mac", "other"] as const)("matches a bare Esc on %s, and not a modified one", (platform) => {
    expect(match(press({ key: "Escape", code: "Escape" }), platform)).toBe("escape");
    expect(match(press({ key: "Escape", shiftKey: true }), platform)).toBeNull();
  });

  it("sends with Ctrl+Enter and stops with Ctrl+., Cmd on macOS", () => {
    expect(match(press({ key: "Enter", ctrlKey: true }), "other")).toBe("send");
    expect(match(press({ key: "Enter", metaKey: true }), "mac")).toBe("send");
    expect(match(press({ key: "Enter" }), "other")).toBeNull();
    expect(match(press({ key: "Enter", ctrlKey: true }), "mac")).toBeNull();
    expect(match(press({ key: ".", ctrlKey: true }), "other")).toBe("stop");
    expect(match(press({ key: ".", metaKey: true }), "mac")).toBe("stop");
  });

  it("lists Ctrl+Enter's three targets, the prompt box, a focused passage and a command's form", () => {
    expect(SHORTCUTS.find((row) => row.action === "send")?.description).toBe(
      "Send the message from the prompt box, ask the agent about a focused passage, or run the command whose form has focus",
    );
  });

  it("matches a bare up arrow for recall, and not a modified one", () => {
    expect(match(press({ key: "ArrowUp" }), "other")).toBe("recall");
    expect(match(press({ key: "ArrowUp", shiftKey: true }), "other")).toBeNull();
  });

  it("opens Help with a bare F1 and the shortcut list with Ctrl+/, Cmd+/ on macOS", () => {
    expect(match(press({ key: "F1", code: "F1" }), "other")).toBe("help");
    expect(match(press({ key: "F1", shiftKey: true }), "other")).toBeNull();
    expect(match(press({ key: "/", ctrlKey: true }), "other")).toBe("shortcuts");
    expect(match(press({ key: "/", metaKey: true }), "mac")).toBe("shortcuts");
    expect(match(press({ key: "/" }), "other")).toBeNull();
  });

  it("focuses the search with Ctrl+K, Cmd+K on macOS, and not with Shift or Alt", () => {
    expect(match(press({ key: "k", code: "KeyK", ctrlKey: true }), "other")).toBe("search");
    expect(match(press({ key: "k", code: "KeyK", metaKey: true }), "mac")).toBe("search");
    expect(match(press({ key: "k", metaKey: true }), "other")).toBeNull();
    expect(match(press({ key: "K", ctrlKey: true, shiftKey: true }), "other")).toBeNull();
    expect(match(press({ key: "k", ctrlKey: true, altKey: true }), "other")).toBeNull();
    expect(match(press({ key: "k" }), "other")).toBeNull();
  });

  it("hides the cards with Alt+C by its code, from the panel's own table and not the page's", () => {
    expect(match(press({ code: "KeyC", key: "ç", altKey: true }), "mac", CARD_KEYS)).toBe("cards");
    expect(match(press({ code: "KeyC", key: "c" }), "other", CARD_KEYS)).toBeNull();
    expect(match(press({ code: "KeyC", key: "c", altKey: true }), "other")).toBeNull();
  });

  it("matches nothing for an unbound key, or for a row listed only", () => {
    expect(match(press({ key: "j", code: "KeyJ", ctrlKey: true }), "other")).toBeNull();
    const listed: Shortcut[] = [{ keys: "Ctrl+K", description: "d", key: "k", primary: true }];
    expect(match(press({ key: "k", ctrlKey: true }), "other", listed)).toBeNull();
  });

  it("steps with F3 and Shift+F3 alike, and with no other modifier", () => {
    expect(match(press({ key: "F3", code: "F3" }), "other")).toBe("step");
    expect(match(press({ key: "F3", code: "F3", shiftKey: true }), "mac")).toBe("step");
    expect(match(press({ key: "F3", code: "F3", ctrlKey: true }), "other")).toBeNull();
    expect(match(press({ key: "F3", code: "F3", altKey: true }), "other")).toBeNull();
  });

  it("puts Cmd in place of Ctrl on macOS for a primary-modifier row", () => {
    const table: Shortcut[] = [
      { action: "escape", keys: "Ctrl+.", description: "d", key: ".", primary: true },
    ];
    expect(match(press({ key: ".", ctrlKey: true }), "other", table)).toBe("escape");
    expect(match(press({ key: ".", metaKey: true }), "other", table)).toBeNull();
    expect(match(press({ key: ".", metaKey: true }), "mac", table)).toBe("escape");
    expect(match(press({ key: ".", ctrlKey: true }), "mac", table)).toBeNull();
  });
});

describe("the collapse shortcuts", () => {
  it.each(["mac", "other"] as const)("match Ctrl+Shift+8 and Ctrl+Shift+9 by code on %s, never Cmd", (platform) => {
    expect(match(press({ code: "Digit8", key: "*", ctrlKey: true, shiftKey: true }), platform)).toBe("toggle-side");
    expect(match(press({ code: "Digit9", key: "(", ctrlKey: true, shiftKey: true }), platform)).toBe("toggle-agent");
    expect(match(press({ code: "Digit9", key: "(", metaKey: true, shiftKey: true }), platform)).toBeNull();
  });
});

describe("platformOf", () => {
  it.each([
    [{ userAgentData: { platform: "macOS" }, platform: "Linux x86_64" }, "mac"],
    [{ userAgentData: { platform: "Windows" }, platform: "MacIntel" }, "other"],
    [{ platform: "MacIntel" }, "mac"],
    [{ platform: "Win32" }, "other"],
    [{}, "other"],
  ])("reads %j as %s", (navigator, platform) => {
    expect(platformOf(navigator as unknown as Navigator)).toBe(platform);
  });
});
