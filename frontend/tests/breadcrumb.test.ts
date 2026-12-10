import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import BreadcrumbNav from "@/shell/BreadcrumbNav.vue";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const OVERVIEW = "sample_dt_overview_2024";

function shellRoot(): HTMLElement {
  return document.querySelector("body [data-tier]") as HTMLElement;
}

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
});

afterEach(unmountAll);

async function shellAt(width: number, at = "/") {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(shellRoot(), width);
  await settle();
  return mounted;
}

async function visit(router: Awaited<ReturnType<typeof shellAt>>["router"], path: string) {
  await router.push(path);
  await settle();
}

describe("the breadcrumb", () => {
  it("says Home on the landing and Home ▸ Corpus ▸ group ▸ view on a corpus view, and sends the retired workspace home", async () => {
    const { router } = await shellAt(1440);
    const crumbs = () => document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent?.trim() ?? null;
    expect(crumbs()).toBe("Home");
    expect(document.querySelector('nav[aria-label="Breadcrumb"] a')).toBeNull();
    await visit(router, "/corpus");
    expect(crumbs()).toBe("Home▸Corpus▸Papers▸Search");
    await visit(router, "/corpus/topics/path");
    expect(crumbs()).toBe("Home▸Corpus▸Topics▸Path");
    await visit(router, "/workspace");
    expect(router.currentRoute.value.path).toBe("/");
    expect(crumbs()).toBe("Home");
    await visit(router, `/workspace/${OVERVIEW}`);
    expect(router.currentRoute.value.path).toBe(`/paper/${OVERVIEW}`);
  });

  it.each([
    ["/corpus/ledger", ["#/", "#/corpus/ledger", "#/corpus/ledger", null]],
    ["/corpus/search", ["#/", "#/corpus/ledger", "#/corpus/ledger", null]],
    ["/corpus/topics/graph", ["#/", "#/corpus/ledger", "#/corpus/topics/table", null]],
    ["/corpus/enrich", ["#/", "#/corpus/ledger", "#/corpus/sync", null]],
    ["/corpus/doctor", ["#/", "#/corpus/ledger", "#/corpus/doctor", null]],
  ])("links every corpus crumb but the last on %s, a group to its first view", async (path, hrefs) => {
    const { router } = await shellAt(1440);
    await visit(router, path);
    const items = [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')];
    expect(items.map((item) => item.querySelector("a")?.getAttribute("href") ?? null)).toEqual(hrefs);
    expect(items.at(-1)?.querySelector("[aria-current]")).not.toBeNull();
  });

  it("names R1's query and paper after Home ▸ Corpus ▸ Search, linking back to the search", async () => {
    const { router } = await shellAt(1440);
    await visit(router, `/paper/${OVERVIEW}?q=twin`);
    const items = [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')];
    expect(items.map((item) => item.textContent?.replace("▸", "").trim())).toEqual(["Home", "Corpus", "Search", "“twin”", OVERVIEW]);
    expect(items[0]?.querySelector("a")?.getAttribute("href")).toBe("#/");
    expect(items[1]?.querySelector("a")?.getAttribute("href")).toBe("#/corpus/ledger");
    expect(items[2]?.querySelector("a")?.getAttribute("href")).toBe(`#/corpus/search?q=twin&sel=${OVERVIEW}`);
    await visit(router, `/paper/${OVERVIEW}`);
    expect(document.querySelectorAll('nav[aria-label="Breadcrumb"] li')).toHaveLength(4);
  });

  it("does not link a crumb with nowhere to go", async () => {
    await mountWithApp({ render: () => h(BreadcrumbNav, { trail: [{ label: "Corpus" }, { label: "Here", to: "/corpus" }] }) });
    expect(document.querySelectorAll("nav a")).toHaveLength(0);
  });

  it("links every crumb but the last, which is the current page", async () => {
    await mountWithApp({ render: () => h(BreadcrumbNav, { trail: [{ label: "Corpus", to: "/corpus" }, { label: "“twin”", to: "/corpus?q=twin" }, { label: "A title" }] }) });
    const items = [...document.querySelectorAll("nav li")];
    expect(items.map((item) => item.querySelector("a")?.getAttribute("href") ?? null)).toEqual(["#/corpus", "#/corpus?q=twin", null]);
    expect(items[2]?.querySelector("[aria-current]")?.getAttribute("aria-current")).toBe("page");
  });

  it("mutes the earlier crumbs and the separators, and sets the current one in the text colour at medium weight", async () => {
    await mountWithApp({ render: () => h(BreadcrumbNav, { trail: [{ label: "Home", to: "/" }, { label: "Corpus" }, { label: "A title" }] }) });
    const items = [...document.querySelectorAll("nav li")];
    const link = items[0]?.querySelector("a") as HTMLElement;
    expect(link.classList).toContain("text-muted-foreground");
    expect(link.classList).toContain("hover:underline");
    expect(link.classList).not.toContain("underline");
    expect(items[1]?.querySelector("span:not([aria-hidden])")?.classList).toContain("text-muted-foreground");
    const current = items[2]?.querySelector("[aria-current]") as HTMLElement;
    expect(current.classList).toContain("font-medium");
    expect(current.classList).not.toContain("text-muted-foreground");
    for (const separator of document.querySelectorAll("nav [aria-hidden]")) expect(separator.classList).toContain("text-muted-foreground");
  });
});
