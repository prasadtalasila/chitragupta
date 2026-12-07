import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as book from "@/api/book";
import * as commands from "@/api/commands";
import * as drafts from "@/api/drafts";
import { LISTED, useCommandsStore } from "@/stores/commands";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import AppShell from "@/shell/AppShell.vue";

import { dossierList } from "./commands-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, tab, text } from "./landing-dom";

vi.mock("@/api/commands", () => ({ getView: vi.fn() }));
vi.mock("@/api/drafts", async (original) => ({ ...(await original<typeof import("@/api/drafts")>()), listDrafts: vi.fn() }));
vi.mock("@/api/book", async (original) => ({ ...(await original<typeof import("@/api/book")>()), getSpecStatus: vi.fn() }));

const DRAFT = "content/drafts/dt-overview/survey.md";
const DOCTOR = { verb: "doctor", command: "python -m chitragupta doctor --json", version: "7.9.1", notes: [], ok: true };

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
  vi.mocked(drafts.listDrafts).mockResolvedValue(dossierList(["dt-overview/survey"]) as never);
  vi.mocked(book.getSpecStatus).mockRejectedValue(new Error("none"));
  vi.mocked(commands.getView).mockReset();
  vi.mocked(commands.getView).mockResolvedValue(DOCTOR);
});

afterEach(unmountAll);

async function at(path: string, width = 1440) {
  const mounted = await mountWithApp(AppShell, {}, path);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return mounted;
}

function handles(): string[] {
  return [...document.querySelectorAll('[role="separator"]')].map((found) => found.getAttribute("aria-label") as string);
}

function list(root: ParentNode = document): HTMLElement {
  return root.querySelector("[data-command-list]") as HTMLElement;
}

function layers(root: ParentNode = document): string[] {
  return [...list(root).querySelectorAll("h3")].map((found) => found.textContent!.trim());
}

function link(leaf: string, root: ParentNode = document): HTMLAnchorElement {
  return [...list(root).querySelectorAll<HTMLAnchorElement>("a")].find((found) => found.textContent?.trim() === leaf) as HTMLAnchorElement;
}

function field(name: string): HTMLInputElement {
  return document.querySelector(`[data-field="${name}"] input`) as HTMLInputElement;
}

function crumbs(): string[] {
  return [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')].map((found) => found.textContent!.replace("▸", "").trim());
}

describe("the Commands screen at 1440px", () => {
  it("draws the list by layer, the view and the Agent, and asks for a choice", async () => {
    await at("/commands");
    expect(useLayoutStore().tier).toBe("wide");
    expect(handles()).toEqual(["Resize commands list", "Resize the console", "Resize Agent pane"]);
    expect(layers()).toEqual(["Corpus", "Draft", "Review", "Doctor", "Figure"]);
    expect(list().querySelectorAll("a")).toHaveLength(LISTED.length);
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe("Commands");
    expect(text()).toContain("Choose a command from the list to see its form.");
    expect(crumbs()).toEqual(["Home", "Commands"]);
    expectNoNumberedReference();
  });

  it("opens a view from a link, filling its form and running nothing", async () => {
    await at(`/commands/review/coverage?draft=${encodeURIComponent(DRAFT)}&queries=twins&k=3`);
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe("review coverage");
    expect(link("review coverage").getAttribute("aria-current")).toBe("page");
    expect(field("draft").value).toBe(DRAFT);
    expect(field("queries").value).toBe("twins");
    expect(field("k").value).toBe("3");
    expect(commands.getView).not.toHaveBeenCalled();
    expect(crumbs()).toEqual(["Home", "Commands", "review coverage"]);
  });

  it("keeps the form's values on the query in a fixed order, and the list takes the person back to them", async () => {
    const { router } = await at("/commands/review/coverage");
    field("k").value = "7";
    field("k").dispatchEvent(new Event("input"));
    field("draft").value = DRAFT;
    field("draft").dispatchEvent(new Event("input"));
    await settle();
    expect(router.currentRoute.value.fullPath).toBe(`/commands/review/coverage?draft=${DRAFT}&k=7`);
    expect(useCommandsStore().queries["review/coverage"]).toEqual({ draft: DRAFT, k: "7" });
    link("doctor").click();
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/commands/doctor");
    expect(link("review coverage").getAttribute("href")).toBe(`#/commands/review/coverage?draft=${DRAFT}&k=7`);
  });

  it("runs the view on Ctrl+Enter from inside it, and on no other key", async () => {
    await at("/commands/doctor");
    const host = document.querySelector("[data-command-host]") as HTMLElement;
    host.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(commands.getView).not.toHaveBeenCalled();
    const event = new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true });
    host.querySelector("button")!.dispatchEvent(event);
    await settle();
    expect(event.defaultPrevented).toBe(true);
    expect(commands.getView).toHaveBeenCalledTimes(1);
    expect(vi.mocked(commands.getView).mock.calls[0]![0].leaf).toBe("doctor");
  });

  it("says when no view has the route's name", async () => {
    await at("/commands/review/nothing");
    expect(document.querySelector('[role="alert"]')?.textContent).toBe("No command view is called review/nothing.");
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe("Commands");
  });
});

describe("the Commands screen at 1024px", () => {
  it("keeps the view and the Agent, and opens the list in a sheet that a choice closes", async () => {
    const { router } = await at("/commands/doctor", 1024);
    expect(useLayoutStore().tier).toBe("medium");
    expect(handles()).toEqual(["Resize the console", "Resize Agent pane"]);
    expect(document.querySelector('[data-pane="commands"]')).toBeNull();
    button("All commands").click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(layers(sheet)).toEqual(["Corpus", "Draft", "Review", "Doctor", "Figure"]);
    link("review agenda", sheet).click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(router.currentRoute.value.path).toBe("/commands/review/agenda");
  });

  it("lists the commands in the view's place until one is chosen", async () => {
    await at("/commands", 1024);
    expect(layers()).toEqual(["Corpus", "Draft", "Review", "Doctor", "Figure"]);
    expect(text()).not.toContain("Choose a command from the list");
  });
});

describe("the Commands screen below 900px", () => {
  it("is the Commands tab beside the Agent, the list first and a view going back to it", async () => {
    const { router } = await at("/commands", 375);
    expect([...document.querySelectorAll('[aria-label="Screens"] [role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Commands", "Agent"]);
    expect(tab("Commands").getAttribute("aria-selected")).toBe("true");
    link("doctor").click();
    await settle();
    expect(router.currentRoute.value.path).toBe("/commands/doctor");
    expect(document.querySelector("[data-command-list]")).toBeNull();
    (document.querySelector('a[href="#/commands"]') as HTMLAnchorElement).click();
    await settle();
    expect(router.currentRoute.value.path).toBe("/commands");
  });
});
