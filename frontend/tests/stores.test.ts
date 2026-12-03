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
  it("holds the project and version from the status, and leaves the link to the agent's stream", async () => {
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.0.0" });
    const connection = useConnectionStore();
    expect(connection.link).toBe("connecting");
    await connection.loadStatus();
    expect(connection.$state).toEqual({ project: "demo", version: "7.0.0", link: "connecting" });
  });

  it("keeps its state when the status is refused", async () => {
    vi.spyOn(client, "getStatus").mockRejectedValue(new client.Refusal("no token"));
    const connection = useConnectionStore();
    await connection.loadStatus();
    expect(connection.$state).toEqual({ project: "", version: "", link: "connecting" });
  });
});

describe("layout", () => {
  it("names its keys: one Agent width for every screen, the rest per screen", () => {
    expect(paneKey("agent")).toBe(AGENT_KEY);
    expect(AGENT_KEY).toBe("chitragupta.layout.agent");
    expect(paneKey("corpus")).toBe("chitragupta.layout.workspace.corpus");
    expect(paneKey("list")).toBe("chitragupta.layout.reader.list");
    expect(paneKey("detail")).toBe("chitragupta.layout.explorer.detail");
    expect(collapsedKey("agent")).toBe("chitragupta.layout.workspace.agent.collapsed");
    expect(collapsedKey("agent", "landing")).toBe("chitragupta.layout.landing.agent.collapsed");
    expect(collapsedKey("detail", "landing")).toBe("chitragupta.layout.explorer.detail.collapsed");
  });

  it("starts from the defaults, the window's width and the workspace", () => {
    const layout = useLayoutStore();
    expect(layout.widths).toEqual({ corpus: 260, list: 260, detail: 320, agent: 380 });
    expect(layout.collapsed).toEqual({ corpus: false, list: false, detail: false, agent: false });
    expect(layout.width).toBe(window.innerWidth);
    expect(layout.screen).toBe("workspace");
  });

  it("reads saved widths and collapsed panes", () => {
    localStorage.setItem(AGENT_KEY, "500");
    localStorage.setItem(paneKey("corpus"), "300");
    localStorage.setItem(collapsedKey("corpus"), "true");
    localStorage.setItem(collapsedKey("agent", "explorer"), "true");
    const layout = useLayoutStore();
    expect(layout.widths).toMatchObject({ corpus: 300, agent: 500 });
    expect(layout.collapsed).toMatchObject({ corpus: true, agent: false });
    layout.setScreen("explorer");
    expect(layout.collapsed.agent).toBe(true);
  });

  it("collapses the Agent per screen while its width is shared", () => {
    const layout = useLayoutStore();
    layout.setScreen("landing");
    layout.setCollapsed("agent", true);
    layout.resize("agent", 450);
    layout.setScreen("reader");
    expect(layout.widths.agent).toBe(450);
    expect(layout.collapsed.agent).toBe(false);
    expect(localStorage.getItem(collapsedKey("agent", "landing"))).toBe("false");
  });

  it("lays a saved width below its minimum out at the minimum without saving it", () => {
    localStorage.setItem(AGENT_KEY, "100");
    const layout = useLayoutStore();
    expect(layout.widths.agent).toBe(100);
    expect(layout.px.agent).toBe(280);
    layout.setCollapsed("agent", true);
    expect(layout.px.agent).toBe(40);
    expect(localStorage.getItem(AGENT_KEY)).toBe("100");
  });

  it.each([
    ["landing", 1440, "wide"],
    ["landing", 1199, "medium"],
    ["landing", 1024, "medium"],
    ["landing", 899, "narrow"],
    ["explorer", 1440, "wide"],
    ["explorer", 1199, "medium"],
    ["explorer", 1024, "medium"],
    ["explorer", 899, "narrow"],
    ["reader", 1440, "wide"],
    ["reader", 1024, "medium"],
    ["workspace", 1200, "wide"],
    ["workspace", 899, "narrow"],
  ] as const)("puts the %s screen at %ipx in the %s tier", (screen, width, tier) => {
    const layout = useLayoutStore();
    layout.setScreen(screen);
    layout.setWidth(width);
    expect(layout.tier).toBe(tier);
  });

  it("drops each screen a tier when a 700px Agent leaves the flexible pane too little", () => {
    localStorage.setItem(AGENT_KEY, "700");
    const layout = useLayoutStore();
    layout.setWidth(1440);
    expect(layout.tier).toBe("wide");
    layout.setWidth(1300);
    expect(layout.tier).toBe("medium");
    layout.setScreen("explorer");
    expect(layout.tier).toBe("medium");
    layout.setScreen("landing");
    expect(layout.tier).toBe("wide");
    layout.setWidth(1024);
    expect(layout.tier).toBe("narrow");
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
