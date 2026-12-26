import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { CARD_SHORTCUT } from "@/cards/keys";
import { GROUPS, keysFor, SHORTCUTS } from "@/keys/shortcuts";
import AppShell from "@/shell/AppShell.vue";
import ShortcutDialog from "@/shell/ShortcutDialog.vue";
import TopBar from "@/shell/TopBar.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

async function settle() {
  await flushPromises();
  await vi.dynamicImportSettled();
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
}

function key(init: KeyboardEventInit, target: EventTarget = document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

function dialog(): HTMLElement | null {
  return document.querySelector('[role="dialog"]');
}

function textBox(): HTMLTextAreaElement {
  const box = document.createElement("textarea");
  document.querySelector('[data-pane="step"]')?.append(box);
  box.focus();
  return box;
}

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.spyOn(client, "getAsset").mockResolvedValue([{ title: "Home", slug: "readme" }]);
});

afterEach(unmountAll);

const ROWS = SHORTCUTS.flatMap((row) => (row.action === "mode" ? [row, CARD_SHORTCUT] : [row]));
const LISTED = GROUPS.flatMap((group) => ROWS.filter((row) => row.group === group));

describe("ShortcutDialog", () => {
  it("lists every row of the table, each available", async () => {
    await mountWithApp(ShortcutDialog);
    useShellStore().shortcutsOpen = true;
    await settle();
    const rows = [...(dialog() as HTMLElement).querySelectorAll("tbody tr")];
    expect(rows.map((row) => row.querySelector("kbd")?.textContent)).toEqual(LISTED.map((row) => row.keys));
    expect(rows.some((row) => row.textContent?.includes("Not yet available"))).toBe(false);
    const passages = rows.find((row) => row.querySelector("kbd")?.textContent === "↑ ↓ Home End Enter");
    expect(passages?.textContent).toContain("Move between the Paper pane's passages, and select the focused one");
    expect(passages?.textContent).not.toContain("Not yet available");
    expect(dialog()?.textContent).toContain("Keyboard shortcuts");
    expect(dialog()?.textContent).not.toMatch(/#\d/);
  });

  it("groups the rows in sections, each with a row and the command before its key", async () => {
    await mountWithApp(ShortcutDialog);
    useShellStore().shortcutsOpen = true;
    await settle();
    const sections = [...(dialog() as HTMLElement).querySelectorAll("section")];
    expect(sections.map((section) => section.querySelector("h3")?.textContent)).toEqual([...GROUPS]);
    for (const section of sections) {
      expect([...section.querySelectorAll("th")].map((cell) => cell.textContent)).toEqual(["Command", "Key"]);
      expect(section.querySelectorAll("tbody tr").length).toBeGreaterThan(0);
    }
  });

  it("shows Cmd on macOS", async () => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    await mountWithApp(ShortcutDialog);
    useShellStore().shortcutsOpen = true;
    await settle();
    const keys = [...(dialog() as HTMLElement).querySelectorAll("kbd")].map((cell) => cell.textContent);
    expect(keys).toEqual(LISTED.map((row) => keysFor(row, "mac")));
    expect(keys).toContain("Cmd+/");
  });
});

describe("the docs button", () => {
  it.each([1440, 375])("opens Help at %ipx, named and with a tooltip", async (width) => {
    stubResizeObserver();
    const { router } = await mountWithApp(TopBar);
    useLayoutStore().setWidth(width);
    await nextTick();
    const docs = document.querySelector('header button[aria-label="Help"]') as HTMLButtonElement;
    docs.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Help");
    docs.click();
    await settle();
    expect(router.currentRoute.value.query.help).toBe("here");
  });
});

describe("AppShell's Help and shortcut keys", () => {
  async function shell() {
    const observer = stubResizeObserver();
    const mounted = await mountWithApp(AppShell);
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    await settle();
    return mounted;
  }

  it("opens Help with F1 from a text box, loaded on first open", async () => {
    const { router } = await shell();
    expect(dialog()).toBeNull();
    expect(key({ key: "F1", code: "F1" }, textBox()).defaultPrevented).toBe(true);
    await settle();
    expect(router.currentRoute.value.query.help).toBe("here");
    expect(dialog()?.textContent).toContain("Help");
    await router.replace({ query: { step: "outline", help: "readme" } });
    key({ key: "F1" });
    await settle();
    expect(router.currentRoute.value.query.help).toBe("readme");
  });

  it("opens the shortcut list with Ctrl+/ from a text box, closing Help", async () => {
    const { router } = await shell();
    await router.replace({ query: { step: "outline", help: "" } });
    await settle();
    expect(key({ key: "/", code: "Slash", ctrlKey: true }, textBox()).defaultPrevented).toBe(true);
    await settle();
    expect(useShellStore().shortcutsOpen).toBe(true);
    expect(router.currentRoute.value.query.help).toBeUndefined();
    expect(dialog()?.textContent).toContain("Keyboard shortcuts");
  });

  it("closes the shortcut list for F1, and leaves Help closed for Ctrl+/ when it is", async () => {
    const { router } = await shell();
    const replace = vi.spyOn(router, "replace");
    key({ key: "/", ctrlKey: true });
    await settle();
    expect(replace).not.toHaveBeenCalled();
    key({ key: "F1" });
    await settle();
    expect(useShellStore().shortcutsOpen).toBe(false);
    expect(router.currentRoute.value.query.help).toBe("here");
  });

  it("leaves Esc to an open Help sheet or shortcut list", async () => {
    const { router } = await shell();
    await router.replace({ query: { step: "outline", help: "" } });
    await settle();
    expect(key({ key: "Escape" }, textBox()).defaultPrevented).toBe(false);
    await router.replace({ query: { step: "outline" } });
    useShellStore().shortcutsOpen = true;
    await settle();
    expect(key({ key: "Escape" }, textBox()).defaultPrevented).toBe(false);
  });
});
