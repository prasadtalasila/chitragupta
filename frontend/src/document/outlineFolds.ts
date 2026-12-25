import { type LabelledList, type LedgerKeys, missing, NOT_IN_LEDGER, outlineFolds, type OutlineHeading } from "@/outline/folds";

export interface ReadFolds {
  // Called after every redraw: a block kept from the last one keeps its button, and a new one is given its own.
  draw(text: string, keys: LedgerKeys): void;
  // Opens whatever folds hide the element.
  reveal(element: Element): void;
}

const LABEL = /^picks:$/i;

function lineOf(block: HTMLElement): number {
  return Number(block.dataset.line);
}

function button(host: HTMLElement, kind: string, onClick: () => void): HTMLButtonElement {
  const kept = host.querySelector<HTMLButtonElement>(":scope > [data-fold]");
  const made = kept ?? document.createElement("button");
  made.type = "button";
  made.dataset.fold = kind;
  made.onclick = onClick;
  return made;
}

// Folds are kept by section heading, so they outlive an edit above them.
export function createReadFolds(root: () => HTMLElement): ReadFolds {
  const opened = new Set<string>();
  const shut = new Set<string>();
  let drawn = { text: "", keys: null as LedgerKeys };
  let used = new Set<Element>();

  const blocks = () => [...root().querySelectorAll<HTMLElement>(":scope > [data-line]")];
  const within = (first: number, last: number) => blocks().filter((block) => lineOf(block) > first && lineOf(block) <= last);

  // A kept block whose list or section is gone.
  function dropUnused(): void {
    for (const left of root().querySelectorAll<HTMLElement>("[data-fold]")) {
      if (used.has(left)) continue;
      if (left.dataset.fold === "picks") left.replaceWith("picks:");
      else left.remove();
    }
  }

  function flip(set: Set<string>, section: string, host: HTMLElement): void {
    if (!set.delete(section)) set.add(section);
    draw(drawn.text, drawn.keys);
    // The one block in the tab order may be among those just hidden.
    for (const block of blocks()) block.tabIndex = block === host ? 0 : -1;
  }

  function hide(first: number, last: number): void {
    for (const block of within(first, last)) {
      block.hidden = true;
      block.dataset.folded = "";
    }
  }

  function drawHeading(host: HTMLElement, { text, line, last }: OutlineHeading): void {
    const folded = shut.has(text);
    const arrow = button(host, "section", () => flip(shut, text, host));
    used.add(arrow);
    arrow.textContent = folded ? "▸" : "▾";
    arrow.setAttribute("aria-label", "Section contents");
    arrow.setAttribute("aria-expanded", String(!folded));
    // Moving a button already in place would take its focus.
    if (!arrow.isConnected) host.prepend(arrow);
    if (folded) hide(line, last);
  }

  function drawPicks(host: HTMLElement, list: LabelledList, keys: LedgerKeys): void {
    const open = opened.has(list.section);
    const count = button(host, "picks", () => flip(opened, list.section, host));
    used.add(count);
    count.textContent = `picks: ${list.picks.length}`;
    const absent = missing(list.picks.map(({ citekey }) => citekey), keys);
    if (absent) count.appendChild(document.createElement("strong")).textContent = ` · ${absent} not parsed in your corpus`;
    count.append(open ? " ▾" : " ▸");
    count.setAttribute("aria-expanded", String(open));
    if (!count.isConnected) host.replaceChildren(count);
    if (!open) hide(list.line, list.last);
  }

  function markAbsent(list: LabelledList, keys: LedgerKeys): void {
    for (const { line, citekey } of list.picks.filter((pick) => missing([pick.citekey], keys))) {
      const code = [...root().querySelectorAll(`li[data-line="${line}"] code`)].find((found) => found.textContent === citekey);
      const label = document.createElement("span");
      label.dataset.absent = "";
      label.textContent = NOT_IN_LEDGER;
      code?.after(label);
    }
  }

  function draw(text: string, keys: LedgerKeys): void {
    drawn = { text, keys };
    used = new Set();
    root().querySelectorAll("[data-absent]").forEach((label) => label.remove());
    for (const block of blocks().filter((found) => "folded" in found.dataset)) {
      block.hidden = false;
      delete block.dataset.folded;
    }
    const at = new Map(blocks().map((block) => [lineOf(block), block]));
    const { headings, lists } = outlineFolds(text);
    for (const list of lists.filter(({ picks }) => picks.length)) {
      markAbsent(list, keys);
      const host = at.get(list.line);
      // A label drawn as part of the text above it is no block of its own, and its list stays open.
      if (host && (LABEL.test(host.textContent!.trim()) || host.querySelector(":scope > [data-fold]"))) drawPicks(host, list, keys);
    }
    for (const heading of headings) {
      const host = at.get(heading.line);
      if (host && heading.last > heading.line) drawHeading(host, heading);
    }
    dropUnused();
  }

  function reveal(element: Element): void {
    const block = blocks().find((found) => found.contains(element));
    if (!block || !("folded" in block.dataset)) return;
    const line = lineOf(block);
    const { headings, lists } = outlineFolds(drawn.text);
    for (const { text, line: first, last } of headings) if (first < line && line <= last) shut.delete(text);
    for (const list of lists) if (list.line < line && line <= list.last) opened.add(list.section);
    draw(drawn.text, drawn.keys);
  }

  return { draw, reveal };
}
