import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useMarksStore } from "@/stores/marks";
import { usePaperStore } from "@/stores/paper";

import { unmountAll } from "./helpers";
import { articles, INTEROP, key, OVERVIEW, stubPage, SYNC } from "./paper-dom";
import { button, chosen, click, popup, prepare, resize, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY_PAPER, FACTORY, TWIN } from "./topics-fixture";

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

const PAPER = `/corpus/topics/table?paper=${FACTORY}`;
const reader = () => popup()?.querySelector<HTMLElement>("[data-reader-heading]") ?? null;
const back = () => button("‹ Details", popup()!);
const esc = () => key(document.activeElement!, { key: "Escape" });

async function at(path: string) {
  const mounted = await topicsAt(path);
  await settled();
  const query = () => mounted.router.currentRoute.value.query;
  return { ...mounted, query };
}

async function opened(path = PAPER) {
  const mounted = await at(path);
  button("Open paper", popup()!).focus();
  await click(button("Open paper", popup()!));
  await vi.waitFor(() => expect(articles()).toHaveLength(3));
  return mounted;
}

describe("a paper read in the details popup", () => {
  it("fills the pane while a paper is read, and follows the pane's width", async () => {
    await opened();
    expect(popup()!.closest('[data-pane="view"]')).not.toBeNull();
    for (const width of [1440, 1024, 390]) {
      resize(width);
      await settled();
      expect(popup()!.classList).toContain("inset-0");
      for (const narrow of ["w-96", "right-2", "bottom-2", "max-h-1/2"]) expect(popup()!.classList).not.toContain(narrow);
      expect(reader()).not.toBeNull();
    }
    expect(document.querySelector("[data-view-bar]")!.closest("[inert]")).toBeNull();
  });

  it.each(["‹ Details", "Esc", "the browser's Back"])("goes back to the details by %s, with the focus on what opened the paper", async (way) => {
    const { router, query, topics } = await opened();
    const { position } = router.options.history.state as { position: number };
    expect(query()).toEqual({ paper: FACTORY, read: FACTORY });
    if (way === "Esc") esc();
    else if (way === "‹ Details") back().click();
    else router.back();
    await vi.waitFor(() => expect(reader()).toBeNull());
    await settled();
    expect([query(), chosen(), topics.settings.paper]).toEqual([{ paper: FACTORY }, FACTORY, FACTORY]);
    expect(router.options.history.state).toMatchObject({ position: position - 1, forward: `${PAPER}&read=${FACTORY}` });
    expect(document.activeElement).toBe(button("Open paper", popup()!));
    esc();
    await settled();
    expect(popup()).toBeNull();
  });

  it.each(["closed", "changed"])("goes back to the details of the paper read when the entry before was %s meanwhile, never showing it", async (how) => {
    const { router, query, topics } = await opened();
    const { position } = router.options.history.state as { position: number };
    back().click();
    await vi.waitFor(() => expect(reader()).toBeNull());
    await settled();
    if (how === "closed") await click(popup()!.querySelector('[aria-label="Close"]') as HTMLElement);
    else topics.selectPaper(ANOMALY_PAPER);
    await settled();
    router.forward();
    await vi.waitFor(() => expect(reader()).not.toBeNull());
    await settled();
    const shown: unknown[] = [];
    const stop = router.afterEach((to) => void shown.push(to.query));
    if (how === "closed") esc();
    else back().click();
    await vi.waitFor(() => expect(reader()).toBeNull());
    await settled();
    stop();
    expect([chosen(), topics.settings.paper, query()]).toEqual([FACTORY, FACTORY, { paper: FACTORY }]);
    expect(shown).toEqual([{ paper: FACTORY }]);
    expect(router.options.history.state.position).toBe(position - 1);
    router.forward();
    await vi.waitFor(() => expect(reader()).not.toBeNull());
    expect(query()).toEqual({ paper: FACTORY, read: FACTORY });
  });

  it.each(["topic", "paper"])("✕ on a paper lets the %s's details go too, and the browser's Back does not show them again", async (kind) => {
    const { router, query, topics } = await at("/corpus/topics/table");
    if (kind === "topic") topics.select(TWIN);
    else topics.selectPaper(FACTORY);
    await settled();
    const open = kind === "topic" ? "Show papers" : "Open paper";
    await click(button(open, popup()!));
    if (kind === "topic") await click(popup()!.querySelector<HTMLElement>("#topic-papers button")!);
    expect(query().read).toBeDefined();
    const left = window.history.length;
    await click(popup()!.querySelector<HTMLElement>('[aria-label="Close"]')!);
    await vi.waitFor(() => expect(popup()).toBeNull());
    expect([query().sel, query().paper, query().read]).toEqual([undefined, undefined, undefined]);
    expect(window.history.length).toBe(left);
    router.back();
    await settled();
    expect(popup()).toBeNull();
  });

  it("goes back once however often it is asked", async () => {
    const { router, query } = await opened();
    const before = vi.spyOn(router, "go");
    back().click();
    back().click();
    await vi.waitFor(() => expect(reader()).toBeNull());
    expect(before).toHaveBeenCalledTimes(1);
    expect(query()).toEqual({ paper: FACTORY });
  });

  it("closes both by ✕", async () => {
    const { query, topics } = await opened();
    await click(popup()!.querySelector('[aria-label="Close"]') as HTMLElement);
    expect([popup(), query(), topics.settings.paper]).toEqual([null, {}, null]);
  });

  it("closes both by ✕ over an answer", async () => {
    const { query } = await at(`/corpus/topics/table?ask=uncovered&read=${FACTORY}`);
    await click(popup()!.querySelector('[aria-label="Close"]') as HTMLElement);
    expect([popup(), query()]).toEqual([null, {}]);
  });

  it("Open full page goes to /paper/<citekey>, where the reader goes on from the same place", async () => {
    const { router } = await opened();
    await click(articles()[1]!);
    usePaperStore().remember(FACTORY, 40);
    const link = [...popup()!.querySelectorAll("a")].find((found) => found.textContent?.trim() === "Open full page")!;
    expect(link.getAttribute("href")).toBe(`#/paper/${FACTORY}`);
    await click(link);
    await vi.waitFor(() => expect(document.querySelector('[data-pane="paper"] article[aria-current="true"]')?.getAttribute("data-index")).toBe("1"));
    expect(router.currentRoute.value.path).toBe(`/paper/${FACTORY}`);
    expect(usePaperStore().scrollTop[FACTORY]).toBe(40);
  });

  it("shows the reader's message for an unparsed paper", async () => {
    await at(`/corpus/topics/table?read=${INTEROP}`);
    await vi.waitFor(() => expect(popup()?.textContent).toContain(`No passages to show for ${INTEROP}.`));
    expect(popup()!.textContent).toContain("no current parsed text");
  });

  it("drops the paper when another topic or paper is chosen", async () => {
    for (const other of ["topic", "paper"]) {
      const { query, topics } = await opened();
      if (other === "topic") topics.select(TWIN);
      else topics.selectPaper(ANOMALY_PAPER);
      await settled();
      expect(reader()).toBeNull();
      expect(query()).not.toHaveProperty("read");
      expect(document.activeElement).toBe(popup()!.querySelector("[data-popup-body]"));
      unmountAll();
    }
  });

  it("keeps the paper over a setting that leaves the choice, and drops it on another view", async () => {
    const { query, topics } = await opened();
    topics.setGroups(3);
    await settled();
    expect(query()).toEqual({ paper: FACTORY, groups: "3", read: FACTORY });
    expect(reader()).not.toBeNull();
    back().click();
    await vi.waitFor(() => expect(reader()).toBeNull());
    expect(query()).toEqual({ paper: FACTORY, groups: "3" });
    await click(button("Open paper", popup()!));
    await switchTo("path");
    expect([reader(), query()]).toEqual([null, { paper: FACTORY, groups: "3" }]);
  });

  it.each([
    [`paper=${FACTORY}&read=${FACTORY}`, FACTORY, { paper: FACTORY }],
    [`sel=${encodeURIComponent(TWIN)}&read=${OVERVIEW}`, OVERVIEW, { sel: TWIN }],
  ])("opens from a link that names it, %s, and leaves no second entry on the way back", async (search, citekey, left) => {
    const { query, router } = await at(`/corpus/topics/table?${search}`);
    const { position } = router.options.history.state as { position: number };
    expect([chosen(), reader()!.textContent]).toEqual([citekey, expect.anything()]);
    expect(document.activeElement).toBe(reader());
    await click(back());
    expect([query(), router.options.history.state.position]).toEqual([left, position]);
    expect(popup()).not.toBeNull();
    expect(document.activeElement).toBe(popup()!.querySelector("[data-popup-body]"));
  });

  it("opens from a link with no choice beside it, with no details to go back to, and Esc closes it", async () => {
    const { query } = await at(`/corpus/topics/table?read=${OVERVIEW}`);
    expect(chosen()).toBe(OVERVIEW);
    expect(back()).toBeUndefined();
    esc();
    await settled();
    expect([popup(), query()]).toEqual([null, {}]);
  });

  it("opens beside the answer the Disagreements view asks for on arriving", async () => {
    const { query } = await at(`/corpus/topics/disagreements?read=${OVERVIEW}`);
    expect([chosen(), query()]).toEqual([OVERVIEW, { ask: "grid", read: OVERVIEW }]);
  });

  it("keeps the focus where a person types when a link opens the paper", async () => {
    const { router } = await at("/corpus/topics/table");
    const prompt = document.querySelector("textarea") ?? document.body.appendChild(document.createElement("textarea"));
    prompt.focus();
    await router.push(`/corpus/topics/table?read=${OVERVIEW}`);
    await settled();
    expect(reader()).not.toBeNull();
    expect(document.activeElement).toBe(prompt);
  });

  it("scrolls the text by the keys from the heading, which a press on nothing gives the focus", async () => {
    await opened();
    popup()!.focus();
    expect(document.activeElement).toBe(reader());
    const text = popup()!.querySelector('[role="feed"]')!.parentElement!;
    const by = vi.fn();
    text.scrollBy = by as never;
    vi.spyOn(text, "scrollHeight", "get").mockReturnValue(2_000);
    for (const pressed of ["ArrowDown", "ArrowUp", "PageDown", "PageUp", " ", "Home", "End"]) expect(key(reader()!, { key: pressed }).defaultPrevented).toBe(true);
    expect(by.mock.calls.map(([, top]) => Math.sign(top as number))).toEqual([1, -1, 1, -1, 1, -1, 1]);
    for (const init of [{ key: "a" }, { key: "End", ctrlKey: true }]) expect(key(reader()!, init).defaultPrevented).toBe(false);
    key(back(), { key: "PageDown" });
    expect(by).toHaveBeenCalledTimes(7);
    articles()[0]!.focus();
    key(articles()[0]!, { key: "ArrowDown" });
    await settled();
    expect(document.activeElement).toBe(articles()[1]);
  });

  it("steps through the marked words by F3, and one Esc clears them before the next goes back", async () => {
    Element.prototype.scrollIntoView = vi.fn();
    await opened();
    const marks = useMarksStore();
    marks.show(["second"]);
    await settled();
    key(document.activeElement!, { key: "F3" });
    await new Promise((done) => requestAnimationFrame(done));
    await vi.waitFor(() => expect(document.activeElement).toBe(articles()[1]));
    expect(popup()!.querySelector('mark[aria-current="true"]')?.textContent).toBe("Second");
    esc();
    await settled();
    expect([marks.active, reader() !== null]).toEqual([false, true]);
    esc();
    await vi.waitFor(() => expect(reader()).toBeNull());
    expect(popup()).not.toBeNull();
  });

  it("draws none of the reader's page around the paper, but its Ask agent and Write summary", async () => {
    await opened();
    const names = [...popup()!.querySelectorAll("button, a")].map((found) => found.textContent!.trim());
    for (const name of ["Ask agent", "Write summary", "Open full page"]) expect(names).toContain(name);
    for (const name of ["Results", "Previous", "Next", "Outline", "Usage"]) expect(names).not.toContain(name);
  });

  it("says why a paper the corpus lacks cannot be read", async () => {
    await at(`/corpus/topics/table?read=${SYNC}`);
    await vi.waitFor(() => expect(popup()?.textContent).toContain(`${SYNC} is not in the corpus`));
  });
});
