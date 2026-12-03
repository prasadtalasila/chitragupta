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
  it("says Home on the landing and Corpus on the explorer, and sends the retired workspace home", async () => {
    const { router } = await shellAt(1440);
    const crumbs = () => document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent?.trim() ?? null;
    expect(crumbs()).toBe("Home");
    await visit(router, "/corpus");
    expect(crumbs()).toBe("Corpus");
    await visit(router, "/workspace");
    expect(router.currentRoute.value.path).toBe("/");
    expect(crumbs()).toBe("Home");
    await visit(router, `/workspace/${OVERVIEW}`);
    expect(router.currentRoute.value.path).toBe(`/paper/${OVERVIEW}`);
  });

  it("names R1's query and paper, linking back to the explorer", async () => {
    const { router } = await shellAt(1440);
    await visit(router, `/paper/${OVERVIEW}?q=twin`);
    const items = [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')];
    expect(items.map((item) => item.textContent?.replace("▸", "").trim())).toEqual(["Corpus", "“twin”", OVERVIEW]);
    expect(items[0]?.querySelector("a")?.getAttribute("href")).toBe(`#/corpus?q=twin&sel=${OVERVIEW}`);
    await visit(router, `/paper/${OVERVIEW}`);
    expect(document.querySelectorAll('nav[aria-label="Breadcrumb"] li')).toHaveLength(2);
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
});
