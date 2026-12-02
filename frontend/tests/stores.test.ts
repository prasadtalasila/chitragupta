import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { AGENT_KEY, collapsedKey, paneKey, useLayoutStore } from "@/stores/layout";
import { useConnectionStore } from "@/stores/connection";
import { useShellStore } from "@/stores/shell";
import { applyMode, savedMode, THEME_KEY, useThemeStore } from "@/stores/theme";

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  setActivePinia(createPinia());
});

describe("theme", () => {
  it("starts from the saved mode, and from system when none or a bad one is saved", () => {
    expect(savedMode(window)).toBe("system");
    localStorage.setItem(THEME_KEY, "dark");
    expect(savedMode(window)).toBe("dark");
    localStorage.setItem(THEME_KEY, "constructor");
    expect(savedMode(window)).toBe("system");
  });

  it("cycles light, dark, system, saving each and writing data-theme", () => {
    localStorage.setItem(THEME_KEY, "light");
    const theme = useThemeStore();
    const seen = [];
    for (let step = 0; step < 3; step += 1) {
      theme.cycle();
      seen.push([theme.mode, localStorage.getItem(THEME_KEY), document.documentElement.dataset.theme]);
    }
    expect(seen).toEqual([
      ["dark", "dark", "dark"],
      ["system", "system", "system"],
      ["light", "light", "light"],
    ]);
  });

  it("writes the mode onto <html> without a style attribute", () => {
    applyMode(document, "dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.hasAttribute("style")).toBe(false);
  });
});

describe("connection", () => {
  it("is connecting until the status answers, then holds the project and version", async () => {
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.0.0" });
    const connection = useConnectionStore();
    expect(connection.link).toBe("connecting");
    await connection.loadStatus();
    expect(connection.$state).toMatchObject({ project: "demo", version: "7.0.0", link: "connected", problem: null });
  });

  it.each([
    [new client.Refusal("no token"), "This page has no token. Open the URL printed in the terminal where you ran chitragupta webapp."],
    [new client.Refusal("403"), "The server refused this page (403). Open the URL"],
    [new SyntaxError("x"), "The server refused this page (no answer)."],
  ])("goes offline and says why on %s", async (error, text) => {
    vi.spyOn(client, "getStatus").mockRejectedValue(error);
    const connection = useConnectionStore();
    await connection.loadStatus();
    expect(connection.link).toBe("offline");
    expect(connection.problem).toContain(text);
  });
});

describe("layout", () => {
  it("names its keys: one Agent width for every screen, the rest per screen", () => {
    expect(paneKey("agent")).toBe(AGENT_KEY);
    expect(AGENT_KEY).toBe("chitragupta.layout.agent");
    expect(paneKey("corpus")).toBe("chitragupta.layout.workspace.corpus");
    expect(collapsedKey("agent")).toBe("chitragupta.layout.workspace.agent.collapsed");
  });

  it("starts from the defaults and the window's width", () => {
    const layout = useLayoutStore();
    expect(layout.widths).toEqual({ corpus: 260, agent: 380 });
    expect(layout.collapsed).toEqual({ corpus: false, agent: false });
    expect(layout.width).toBe(window.innerWidth);
  });

  it("reads saved widths and collapsed panes", () => {
    localStorage.setItem(AGENT_KEY, "500");
    localStorage.setItem(paneKey("corpus"), "300");
    localStorage.setItem(collapsedKey("corpus"), "true");
    const layout = useLayoutStore();
    expect(layout.widths).toEqual({ corpus: 300, agent: 500 });
    expect(layout.collapsed).toEqual({ corpus: true, agent: false });
  });

  it("takes its tier from the width, counting a collapsed pane as its strip", () => {
    const layout = useLayoutStore();
    layout.setWidth(1440);
    expect(layout.tier).toBe("wide");
    layout.resize("agent", 900);
    expect(layout.tier).toBe("medium");
    layout.setCollapsed("agent", true);
    expect(layout.tier).toBe("wide");
    layout.setWidth(375);
    expect(layout.tier).toBe("narrow");
  });

  it("saves a resize in whole px, and reads a size below halfway to the minimum as the strip", () => {
    const layout = useLayoutStore();
    layout.resize("corpus", 321.4);
    layout.resize("corpus", 40.00000000032);
    expect(layout.widths.corpus).toBe(321);
    expect(layout.collapsed.corpus).toBe(true);
    expect(localStorage.getItem(paneKey("corpus"))).toBe("321");
    layout.resize("agent", 279.99999999936);
    expect(layout.collapsed.agent).toBe(false);
    expect(layout.widths.agent).toBe(280);
    layout.resize("corpus", 200);
    expect(layout.collapsed.corpus).toBe(false);
  });

  it("saves the collapsed state per pane", () => {
    const layout = useLayoutStore();
    layout.setCollapsed("agent", true);
    expect(localStorage.getItem(collapsedKey("agent"))).toBe("true");
    layout.setCollapsed("agent", false);
    expect(layout.collapsed.agent).toBe(false);
  });
});

describe("shell", () => {
  it("knows when a sheet is open", () => {
    const shell = useShellStore();
    expect(shell.anyOpen).toBe(false);
    shell.menuOpen = true;
    expect(shell.anyOpen).toBe(true);
    shell.menuOpen = false;
    shell.corpusDrawerOpen = true;
    expect(shell.anyOpen).toBe(true);
  });
});
