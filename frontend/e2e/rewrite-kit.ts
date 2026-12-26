import type { Page } from "puppeteer-core";

export const WAIT = { timeout: 30_000 };
export const BAR = "[data-selection-bar]";
export const EDITOR = "[data-edit-side] .cm-content";

export const pressOnceItIsThere = (page: Page, within: string, name: string) =>
  page.waitForFunction(
    (where, label) => {
      const found = [...(document.querySelector(where)?.querySelectorAll("button") ?? [])].find((each) => each.textContent!.trim() === label && !each.disabled);
      found?.click();
      return Boolean(found);
    },
    { ...WAIT, polling: 200 },
    within,
    name,
  );

export const scrollToAndSelect = (page: Page, words: string) =>
  page.waitForFunction(
    (editor, bar, text) => {
      const content = document.querySelector<HTMLElement>(editor)!;
      const line = [...content.querySelectorAll(".cm-line")].find((each) => each.textContent!.includes(text));
      if (!line) {
        content.parentElement!.scrollBy(0, 200);
        return false;
      }
      line.scrollIntoView({ block: "center" });
      content.focus();
      const range = document.createRange();
      const start = line.textContent!.indexOf(text);
      const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
      let at = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const next = at + node.textContent!.length;
        if (at <= start && start < next) range.setStart(node, start - at);
        if (at < start + text.length && start + text.length <= next) range.setEnd(node, start + text.length - at);
        at = next;
      }
      document.getSelection()!.removeAllRanges();
      document.getSelection()!.addRange(range);
      return document.querySelector(`${bar} [data-rewrite-count]`) !== null;
    },
    { ...WAIT, polling: 300 },
    EDITOR,
    BAR,
    words,
  );
