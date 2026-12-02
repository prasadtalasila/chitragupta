import { describe, expect, it } from "vitest";

import { match, platformOf, type Shortcut, SHORTCUTS } from "@/keys/shortcuts";

function press(init: Partial<KeyboardEvent>): KeyboardEvent {
  return { key: "", code: "", ctrlKey: false, shiftKey: false, altKey: false, metaKey: false, ...init } as KeyboardEvent;
}

const PANES = [
  ["focus-corpus", "Digit1", "!"],
  ["focus-paper", "Digit2", "@"],
  ["focus-agent", "Digit3", "#"],
] as const;

describe("SHORTCUTS", () => {
  it("binds the pane shortcuts, Esc and the prompt box's keys, and no single character", () => {
    expect(SHORTCUTS.map((row) => row.action)).toEqual([
      "focus-corpus",
      "focus-paper",
      "focus-agent",
      "escape",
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

  it("matches a bare up arrow for recall, and not a modified one", () => {
    expect(match(press({ key: "ArrowUp" }), "other")).toBe("recall");
    expect(match(press({ key: "ArrowUp", shiftKey: true }), "other")).toBeNull();
  });

  it("matches nothing for an unbound key", () => {
    expect(match(press({ key: "k", code: "KeyK", ctrlKey: true }), "other")).toBeNull();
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
