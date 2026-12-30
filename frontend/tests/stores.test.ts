import { readFileSync } from "node:fs";
import path from "node:path";

import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { STRIP } from "@/layout/sizes";
import { HANDLE, PAPER_MIN } from "@/layout/tiers";
import { AGENT_KEY, collapsedKey, paneKey, useLayoutStore } from "@/stores/layout";
import { useConnectionStore } from "@/stores/connection";
import { useShellStore } from "@/stores/shell";
import { applyMode, savedMode, THEME_KEY, useThemeStore } from "@/stores/theme";

import { systemTheme } from "./helpers";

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

  it.each([
    [false, ["dark", "light", "dark"]],
    [true, ["light", "dark", "light"]],
  ])("follows the system until the first press, then changes what is seen on every press (dark system: %s)", (dark, expected) => {
    systemTheme(dark);
    const theme = useThemeStore();
    expect([theme.mode, theme.dark]).toEqual(["system", dark]);
    const seen = expected.map(() => {
      theme.toggle();
      return [theme.mode, localStorage.getItem(THEME_KEY), document.documentElement.dataset.theme, theme.dark];
    });
    expect(seen).toEqual(expected.map((mode) => [mode, mode, mode, mode === "dark"]));
  });

  it("follows a change of the system's theme only until a theme is chosen", () => {
    const system = systemTheme(false);
    const theme = useThemeStore();
    system.change(true);
    expect(theme.dark).toBe(true);
    theme.toggle();
    expect(theme.dark).toBe(false);
    system.change(false);
    system.change(true);
    expect(theme.dark).toBe(false);
  });

  it("asks a browser that darkens pages to leave the light theme light", () => {
    const tokens = readFileSync(path.join(import.meta.dirname, "..", "src", "styles", "tokens.css"), "utf8");
    expect(/:root\[data-theme="light"\] \{\s*color-scheme: ([^;]+);/.exec(tokens)?.[1]).toBe("only light");
  });

  it("writes the mode onto <html> without a style attribute", () => {
    applyMode(document, "dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.hasAttribute("style")).toBe(false);
  });
});

describe("connection", () => {
  it("holds the project, version and minimum passage length from the status, and leaves the link to the agent's stream", async () => {
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.0.0", min_passage_chars: 60 });
    const connection = useConnectionStore();
    expect(connection.link).toBe("connecting");
    expect(connection.minPassageChars).toBeNull();
    await connection.loadStatus();
    expect(connection.$state).toEqual({ project: "demo", version: "7.0.0", minPassageChars: 60, link: "connecting" });
  });

  it("keeps its state when the status is refused", async () => {
    vi.spyOn(client, "getStatus").mockRejectedValue(new client.Refusal("no token"));
    const connection = useConnectionStore();
    await connection.loadStatus();
    expect(connection.$state).toEqual({ project: "", version: "", minPassageChars: null, link: "connecting" });
  });
});

describe("layout", () => {
  it("names its keys: one Agent width for every screen, the rest per screen", () => {
    expect(paneKey("agent")).toBe(AGENT_KEY);
    expect(AGENT_KEY).toBe("chitragupta.layout.agent");
    expect(paneKey("list")).toBe("chitragupta.layout.reader.list");
    expect(paneKey("menu")).toBe("chitragupta.layout.corpus.menu");
    expect(collapsedKey("agent")).toBe("chitragupta.layout.landing.agent.collapsed");
    expect(collapsedKey("agent", "draft")).toBe("chitragupta.layout.draft.agent.collapsed");
    expect(collapsedKey("menu", "landing")).toBe("chitragupta.layout.corpus.menu.collapsed");
  });

  it("starts from the defaults, the window's width and the landing", () => {
    const layout = useLayoutStore();
    expect(layout.widths).toEqual({ list: 260, rail: 280, subway: 260, menu: 240, profiles: 240, files: 260, agent: 380 });
    expect(layout.collapsed).toEqual({ list: false, rail: false, subway: false, menu: false, profiles: false, files: false, agent: false });
    expect(layout.width).toBe(window.innerWidth);
    expect(layout.screen).toBe("landing");
  });

  it("reads saved widths and collapsed panes", () => {
    localStorage.setItem(AGENT_KEY, "500");
    localStorage.setItem(paneKey("list"), "300");
    localStorage.setItem(collapsedKey("list"), "true");
    localStorage.setItem(collapsedKey("agent", "corpus"), "true");
    expect(collapsedKey("files", "dossier")).toBe("chitragupta.layout.dossier.files.collapsed");
    const layout = useLayoutStore();
    expect(layout.widths).toMatchObject({ list: 300, agent: 500 });
    expect(layout.collapsed).toMatchObject({ list: true, agent: false });
    layout.setScreen("corpus");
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
    ["corpus", 1440, "wide"],
    ["corpus", 1199, "medium"],
    ["corpus", 1024, "medium"],
    ["corpus", 899, "narrow"],
    ["reader", 1440, "wide"],
    ["reader", 1024, "medium"],
    ["draft", 1200, "wide"],
    ["draft", 899, "narrow"],
  ] as const)("puts the %s screen at %ipx in the %s tier", (screen, width, tier) => {
    const layout = useLayoutStore();
    layout.setScreen(screen);
    layout.setWidth(width);
    expect(layout.tier).toBe(tier);
  });

  it("keeps the wide tier when a drag stops at the Paper's minimum", () => {
    const layout = useLayoutStore();
    layout.setScreen("draft");
    layout.setWidth(1440);
    layout.resize("agent", 1440 - 2 * HANDLE - layout.px.rail - PAPER_MIN);
    expect(layout.tier).toBe("wide");
    expect(layout.yielded).toBe(false);
    expect(layout.workMin).toBe(200 + HANDLE + PAPER_MIN);
    layout.setWidth(1024);
    expect(layout.workMin).toBe(PAPER_MIN);
  });

  it("chooses the tier from the minimums and fits saved widths beside the flexible pane", () => {
    localStorage.setItem(paneKey("list"), "700");
    localStorage.setItem(AGENT_KEY, "700");
    const layout = useLayoutStore();
    layout.setScreen("reader");
    layout.setWidth(1440);
    expect(layout.tier).toBe("wide");
    expect(layout.px).toMatchObject({ list: 514, agent: 543 });
    expect(layout.widths).toMatchObject({ list: 700, agent: 700 });
    layout.setWidth(1200);
    expect(layout.tier).toBe("wide");
    expect(layout.px.list + layout.px.agent + 2 * HANDLE + PAPER_MIN).toBeLessThanOrEqual(1200);
    layout.setWidth(1024);
    expect(layout.tier).toBe("medium");
    expect(layout.px).toMatchObject({ list: 700, agent: 1024 - HANDLE - PAPER_MIN });
    layout.setWidth(899);
    expect(layout.tier).toBe("narrow");
    expect(layout.px).toMatchObject({ list: 700, agent: 700 });
  });

  it("leaves widths that fit as they are, and shrinks only a pane above its minimum", () => {
    const layout = useLayoutStore();
    layout.setScreen("reader");
    layout.setWidth(1440);
    expect(layout.px).toEqual(layout.widths);
    layout.resize("agent", 1200);
    layout.setCollapsed("list", true);
    expect(layout.px).toMatchObject({ list: STRIP, agent: 1440 - STRIP - 2 * HANDLE - PAPER_MIN });
    layout.setCollapsed("list", false);
    layout.resize("list", 200);
    expect(layout.px).toMatchObject({ list: 200, agent: 1440 - 200 - 2 * HANDLE - PAPER_MIN });
    layout.setScreen("landing");
    expect(layout.px.agent).toBe(1440 - HANDLE - PAPER_MIN);
  });

  it("saves a resize in whole px, and reads a size below halfway to the minimum as the strip", () => {
    const layout = useLayoutStore();
    layout.resize("list", 321.4);
    layout.resize("list", 40.00000000032);
    expect(layout.widths.list).toBe(321);
    expect(layout.collapsed.list).toBe(true);
    expect(localStorage.getItem(paneKey("list"))).toBe("321");
    layout.resize("agent", 279.99999999936);
    expect(layout.collapsed.agent).toBe(false);
    expect(layout.widths.agent).toBe(280);
    layout.resize("list", 200);
    expect(layout.collapsed.list).toBe(false);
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
