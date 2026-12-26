import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { isContents, titleOf } from "@/help/contents";
import HelpSheet from "@/shell/HelpSheet.vue";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, unmountAll } from "./helpers";

const CONTENTS = [
  { title: "Home", slug: "readme" },
  { title: "Outline and retrieval", slug: "web-outline-and-retrieval" },
  { title: "Writing", children: [{ title: "Book", children: [{ title: "Outline", slug: "book-outline" }] }] },
];

const PAGES: Record<string, string> = {
  "help/readme.html":
    '<h1 id="help-home">Home</h1><p>See <a href="#/?help=book-outline" data-help="book-outline" data-at="-the-plan">the outline</a>' +
    ' and <a href="#/?help=readme" data-help="readme" data-at="more">more</a>' +
    ' or <a href="https://example.org" target="_blank" rel="noopener noreferrer">a site</a>' +
    ' or <a href="#/?help=book-outline" data-help="book-outline">the outline page</a>.</p><h2 id="help-more">More</h2>',
  "help/web-outline-and-retrieval.html":
    '<h1 id="help--outline">Outline and retrieval</h1><h2 id="help--step-1-declare-your-own-structure">Declare</h2>' +
    '<p><a href="#/?help=readme" data-help="readme" data-at="more">home, more</a> <a href="#/?help=web-outline-and-retrieval" data-help="web-outline-and-retrieval" data-at="-outline">up</a></p>',
  "help/book-outline.html": '<h1 id="help-outline">Outline</h1><h2 id="help--the-plan">🗺 The plan</h2>',
};

async function settle() {
  await flushPromises();
  await vi.dynamicImportSettled();
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

function sheet(): HTMLElement {
  return document.querySelector('[role="dialog"]') as HTMLElement;
}

function button(name: string): HTMLButtonElement {
  return [...sheet().querySelectorAll("button")].find(
    (candidate) => (candidate.getAttribute("aria-label") ?? candidate.textContent?.trim()) === name,
  ) as HTMLButtonElement;
}

function link(text: string): HTMLAnchorElement {
  return [...sheet().querySelectorAll("a")].find((candidate) => candidate.textContent === text) as HTMLAnchorElement;
}

function click(element: Element): MouseEvent {
  const event = new MouseEvent("click", { bubbles: true, cancelable: true });
  element.dispatchEvent(event);
  return event;
}

async function openAt(help: string | null, pane = "agent") {
  const mounted = await mountWithApp(HelpSheet);
  await mounted.router.replace({ query: { step: "outline", pane, help } });
  await settle();
  return mounted;
}

beforeEach(() => {
  vi.spyOn(client, "getAsset").mockResolvedValue(CONTENTS);
  vi.spyOn(client, "getAssetText").mockImplementation(async (path) => {
    const page = PAGES[path];
    if (page === undefined) throw new client.Refusal("404");
    return page;
  });
});

afterEach(unmountAll);

describe("isContents and titleOf", () => {
  it("accepts the build's nested contents and finds a page's title at any depth", () => {
    expect(isContents(CONTENTS)).toBe(true);
    expect(titleOf(CONTENTS, "book-outline")).toBe("Outline");
    expect(titleOf(CONTENTS, "gone")).toBeUndefined();
  });

  it.each([
    [{}],
    [[{ slug: "x" }]],
    [[{ title: "A", slug: "../api" }]],
    [[{ title: "A", slug: "a", children: [] }]],
    [[{ title: "A", children: "no" }]],
    [[null]],
  ])("refuses %j", (doc) => {
    expect(isContents(doc)).toBe(false);
  });
});

describe("HelpSheet", () => {
  it("opens on the route's help query with the contents, nested as the docs site's nav", async () => {
    await openAt("");
    expect(client.getAsset).toHaveBeenCalledWith("help/index.json", isContents);
    const nav = sheet().querySelector('nav[aria-label="Help contents"]') as HTMLElement;
    expect(nav.textContent).toContain("Writing");
    expect(nav.querySelector("ul ul ul a")?.textContent).toBe("Outline");
    expect(link("Home").getAttribute("href")).toBe("#/?help=readme");
  });

  it("loads a page from the contents, shows it and moves focus to it", async () => {
    const { router } = await openAt("");
    expect(click(link("Home")).defaultPrevented).toBe(true);
    await settle();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", pane: "agent", help: "readme" });
    expect(client.getAssetText).toHaveBeenCalledWith("help/readme.html");
    const article = sheet().querySelector("article") as HTMLElement;
    expect(article.querySelector("h1")?.textContent).toBe("Home");
    expect(document.activeElement).toBe(article);
  });

  it("follows an in-sheet link to another page and its heading", async () => {
    const { router } = await openAt("readme");
    expect(click(link("the outline")).defaultPrevented).toBe(true);
    await settle();
    expect(router.currentRoute.value.query.help).toBe("book-outline");
    expect(document.activeElement?.id).toBe("help--the-plan");
  });

  it("opens a linked page at its top when the link names no heading", async () => {
    await openAt("readme");
    click(link("the outline page"));
    await settle();
    expect(document.activeElement).toBe(sheet().querySelector("article"));
    expect(sheet().querySelector("article h1")?.textContent).toBe("Outline");
  });

  it("moves to a heading on the same page without loading it again", async () => {
    await openAt("readme");
    click(link("more"));
    await settle();
    expect(document.activeElement?.id).toBe("help-more");
    expect(client.getAssetText).toHaveBeenCalledTimes(1);
  });

  it("leaves an outside link, and a click on text, to the browser", async () => {
    await openAt("readme");
    expect(click(link("a site")).defaultPrevented).toBe(false);
    expect(click(sheet().querySelector("article p") as HTMLElement).defaultPrevented).toBe(false);
  });

  it("shows the page asked for last when an earlier one answers after it", async () => {
    let answer: (page: string) => void = () => {};
    vi.mocked(client.getAssetText).mockImplementationOnce(() => new Promise((done) => (answer = done)));
    const { router } = await openAt("readme");
    await router.replace({ query: { help: "book-outline" } });
    await settle();
    answer(PAGES["help/readme.html"] as string);
    await settle();
    expect(sheet().querySelector("article h1")?.textContent).toBe("Outline");
  });

  it("says when a page's fragment is missing, and goes back to the contents", async () => {
    vi.spyOn(client, "getAsset").mockResolvedValue([...CONTENTS, { title: "Lost", slug: "lost" }]);
    const { router } = await openAt("lost");
    expect(sheet().textContent).toContain("This help page could not be loaded (refused: 404).");
    button("Contents").click();
    await settle();
    expect(router.currentRoute.value.query.help).toBe("");
  });

  it("reads a bare help query as the contents", async () => {
    await openAt(null);
    expect(sheet().querySelector('nav[aria-label="Help contents"]')).not.toBeNull();
  });

  it("says when no page has the asked-for name", async () => {
    await openAt("gone");
    expect(sheet().textContent).toContain("There is no help page by that name.");
    expect(client.getAssetText).not.toHaveBeenCalled();
  });

  it("says when the contents cannot be loaded", async () => {
    vi.spyOn(client, "getAsset").mockRejectedValue(new client.Refusal("no answer"));
    await openAt("");
    expect(sheet().textContent).toContain("The help pages could not be loaded (refused: no answer).");
  });

  it("closes by dropping the help query and keeping the pane", async () => {
    const { router } = await openAt("", "paper");
    button("Close").click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", pane: "paper" });
  });

  it("opens the shortcut list in its place", async () => {
    const { router } = await openAt("");
    button("Keyboard shortcuts").click();
    await settle();
    expect(useShellStore().shortcutsOpen).toBe(true);
    expect(router.currentRoute.value.query.help).toBeUndefined();
  });
});

describe("This page and All help", () => {
  const HERE = "help--step-1-declare-your-own-structure";

  async function openHere() {
    const mounted = await mountWithApp(HelpSheet);
    await mounted.router.replace({ query: { step: "outline", help: "here" } });
    await settle();
    return mounted;
  }

  function pressed(): string[] {
    return [...sheet().querySelectorAll('[role="group"][aria-label="Help shown"] [aria-pressed="true"]')].map((found) => found.textContent!.trim());
  }

  it("opens the guide at the current step's section, with no way back to the contents but All help", async () => {
    await openHere();
    expect(pressed()).toEqual(["This page"]);
    expect(client.getAssetText).toHaveBeenCalledWith("help/web-outline-and-retrieval.html");
    expect(document.activeElement?.id).toBe(HERE);
    expect(button("Contents")).toBeUndefined();
  });

  it("shows the full contents one press away, and comes back to the section", async () => {
    const { router } = await openHere();
    button("All help").click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", help: "" });
    expect(pressed()).toEqual(["All help"]);
    expect(sheet().querySelector('nav[aria-label="Help contents"]')).not.toBeNull();
    button("This page").click();
    await settle();
    expect(router.currentRoute.value.query.help).toBe("here");
    expect(document.activeElement?.id).toBe(HERE);
  });

  it("opens a link to another guide page under All help, at its heading", async () => {
    const { router } = await openHere();
    click(link("home, more"));
    await settle();
    expect(router.currentRoute.value.query.help).toBe("readme");
    expect(pressed()).toEqual(["All help"]);
    expect(button("Contents")).toBeDefined();
    expect(document.activeElement?.id).toBe("help-more");
  });

  it("moves within the guide page without leaving This page", async () => {
    await openHere();
    click(link("up"));
    await settle();
    expect(pressed()).toEqual(["This page"]);
    expect(document.activeElement?.id).toBe("help--outline");
  });

  it("returns to the section from the same guide page opened under All help", async () => {
    await openAt("web-outline-and-retrieval");
    expect(pressed()).toEqual(["All help"]);
    expect(document.activeElement).toBe(sheet().querySelector("article"));
    button("This page").click();
    await settle();
    expect(document.activeElement?.id).toBe("help--step-1-declare-your-own-structure");
    expect(client.getAssetText).toHaveBeenCalledTimes(1);
  });
});
