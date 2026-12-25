import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

const TEXT = ["# Twins", ...Array.from({ length: 8 }, (_, index) => ["", `Block ${index + 1}.`]).flat(), ""].join("\n");
const ROW = 40;

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  withToken();
  observer = stubResizeObserver();
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
      return new Promise(() => undefined);
    }),
  );
});
afterEach(() => {
  vi.useRealTimers();
  unmountAll();
  vi.restoreAllMocks();
});

async function sideBySide() {
  await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: "split" }) });
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
  await vi.waitFor(() => expect(document.querySelectorAll("[data-read] > [data-line]")).toHaveLength(9));
  const read = document.querySelector<HTMLElement>("[data-read]")!;
  [...read.querySelectorAll<HTMLElement>(":scope > [data-line]")].forEach((block, index) => {
    vi.spyOn(block, "offsetTop", "get").mockReturnValue(1000 + index * ROW);
    vi.spyOn(block, "getBoundingClientRect").mockImplementation(() => ({ top: index * ROW - read.scrollTop, bottom: (index + 1) * ROW - read.scrollTop }) as DOMRect);
  });
  return { read, scroller: document.querySelector<HTMLElement>(".cm-scroller")! };
}

describe("side by side, a scroll the other side made", () => {
  it("never moves back the side the person scrolled, however late its echo arrives", async () => {
    const { read, scroller } = await sideBySide();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    read.scrollTop = 4 * ROW + 10;
    read.dispatchEvent(new Event("scroll"));
    expect(scroller.scrollTop).toBeGreaterThan(0);
    vi.advanceTimersByTime(1000);
    scroller.dispatchEvent(new Event("scroll"));
    expect(read.scrollTop).toBe(4 * ROW + 10);
  });

  it("follows the person once they scroll the other side to another line", async () => {
    const { read, scroller } = await sideBySide();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    read.scrollTop = 4 * ROW + 10;
    read.dispatchEvent(new Event("scroll"));
    vi.advanceTimersByTime(1000);
    scroller.scrollTop = 0;
    scroller.dispatchEvent(new Event("scroll"));
    expect(read.scrollTop).toBe(1000);
  });
});
