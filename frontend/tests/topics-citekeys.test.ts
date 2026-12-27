import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { INTEROP, key, stubPage, SYNC } from "./paper-dom";
import { button, chosen, click, popup, prepare, settled, topicsAt } from "./topics-dom";
import { GRAPH, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(() => {
  stubPage();
  prepare();
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const PATH = `/corpus/topics/path?${new URLSearchParams([["pin", TWIN], ["pin", STANDARDS], ["ask", "path-semantic"]])}`;
const UNCOVERED = "/corpus/topics/table?ask=uncovered";
const reading = () => popup()?.getAttribute("data-reading") ?? null;
const link = (citekey: string) => [...document.querySelectorAll<HTMLAnchorElement>("[data-popup-view] a, [data-popup-body] a")].find((found) => found.textContent === citekey)!;

async function at(path: string) {
  const mounted = await topicsAt(path, 1440, () => topicsServer(() => Promise.resolve({ ...GRAPH, uncovered: [INTEROP] })));
  const place = () => [mounted.router.currentRoute.value.fullPath, mounted.router.options.history.state.position as number] as const;
  return { ...mounted, place };
}

async function read(citekey: string) {
  link(citekey).focus();
  await click(link(citekey));
  await vi.waitFor(() => expect(popup()!.querySelector("[data-reader-heading]")).not.toBeNull());
  await settled();
}

async function gone() {
  await vi.waitFor(() => expect(reading()).toBeNull());
  await settled();
}

describe("a citekey in the Topics views", () => {
  it.each([[UNCOVERED, INTEROP], [PATH, SYNC]])("is a real link on %s, which a modified click follows", async (path, citekey) => {
    const { place } = await at(path);
    const before = place();
    expect(link(citekey).getAttribute("href")).toBe(`#/paper/${citekey}`);
    for (const held of ["ctrlKey", "metaKey", "shiftKey", "altKey"]) {
      let prevented = true;
      link(citekey).addEventListener("click", (sent) => {
        prevented = sent.defaultPrevented;
        sent.preventDefault();
      }, { once: true });
      link(citekey).dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, [held]: true }));
      await settled();
      expect([prevented, place(), reading()]).toEqual([false, before, null]);
    }
  });

  it("opens in the popup from Uncovered, and goes back to the list", async () => {
    const { place } = await at(UNCOVERED);
    await read(INTEROP);
    expect([reading(), place()[0]]).toEqual([INTEROP, `${UNCOVERED}&read=${INTEROP}`]);
    await click(button("‹ Details", popup()!));
    await gone();
    expect([chosen(), place()[0], document.activeElement]).toEqual(["Uncovered papers", UNCOVERED, link(INTEROP)]);
  });

  it.each(["Escape", "✕", "the browser's Back"])("opens over a path with no details behind, and %s leaves the path in its own entry", async (way) => {
    const { place, router } = await at(PATH);
    const before = place();
    await read(SYNC);
    expect([reading(), button("‹ Details", popup()!), place()[1]]).toEqual([SYNC, undefined, before[1] + 1]);
    if (way === "Escape") key(document.activeElement!, { key: way });
    else if (way === "✕") (popup()!.querySelector('[aria-label="Close"]') as HTMLElement).click();
    else router.back();
    await gone();
    expect([popup(), place(), document.activeElement]).toEqual([null, before, link(SYNC)]);
  });
});
