import { reactive } from "vue";

import type { AuthorshipPayload } from "@/api/generated/review/authorship";
import { authorship } from "@/api/reads";
import { loadProblem } from "@/api/problems";

export interface Tinted {
  line: number;
  kind: "word" | "equation" | "code" | "figure";
  text: string;
  title: string;
  author: string;
  // 0 for the agents, whose wash is the plain one.
  hue: number;
}

const AGENTS = "agents";
// Words whose author no name was set for.
const NOBODY = "person";
const HUES = 6;

interface TintState {
  // Moves on when the authors change with the text left as it was: ranges asked for before then are not shown.
  edition: number;
  on: boolean;
  ranges: Tinted[];
  problem: string;
  // As the report's rows list them; empty until it has loaded once.
  authors: string[];
  shown: string[];
}

const states = reactive<Record<string, TintState>>({});

export function tintOf(draft: string): TintState {
  return (states[draft] ??= { edition: 0, on: false, ranges: [], problem: "", authors: [], shown: [] });
}

export function namesPeople(state: TintState): boolean {
  return state.authors.some((author) => author !== AGENTS && author !== NOBODY);
}

export function hueOf(state: TintState, author: string): number {
  return author === AGENTS ? 0 : (state.authors.filter((each) => each !== AGENTS).indexOf(author) % HUES) + 1;
}

export function toggleAuthor(draft: string, author: string): void {
  const state = tintOf(draft);
  state.shown = state.shown.includes(author) ? state.shown.filter((each) => each !== author) : [...state.shown, author];
}

export function authorsChanged(draft: string): void {
  const state = tintOf(draft);
  state.edition++;
  state.on = false;
}

function titleOf(kind: string, author: string, skill: string, declared: boolean): string {
  // Whoever creates an equation, a code block or a figure keeps it, whatever is changed in it later.
  if (author === AGENTS && !declared) return kind === "word" ? `Untouched since ${skill} wrote it` : `Created by ${skill}`;
  const named = author === NOBODY ? "someone with no name set" : author;
  return `${kind === "word" ? "Written" : "Created"} by ${author === AGENTS ? "an agent" : named}${declared ? " (declared)" : ""}`;
}

export async function toggleTint(draft: string): Promise<void> {
  const state = tintOf(draft);
  if (state.on) {
    state.on = false;
    return;
  }
  try {
    let edition: number;
    let payload: AuthorshipPayload;
    do {
      edition = state.edition;
      payload = await authorship(draft);
    } while (edition !== state.edition);
    state.authors = payload.rows.map((row) => row.author);
    state.shown = [AGENTS];
    // With nobody named only the agents are ever shown, so theirs are the only ranges.
    const ranges = namesPeople(state) ? payload.tint : payload.tint.filter((range) => range.author === AGENTS);
    state.ranges = ranges.map(({ line, kind, text, skill, author, declared }) => ({
      line,
      kind: kind as Tinted["kind"],
      text,
      title: titleOf(kind, author, skill, declared),
      author,
      hue: hueOf(state, author),
    }));
    state.problem = "";
    state.on = true;
  } catch (error) {
    state.problem = loadProblem(error, "list") ?? "The server is not answering.";
  }
}

// The words `review authorship` counts, so markup between them in a range never has to match.
const WORD = /[\p{L}\p{N}](?:[\p{L}\p{N}_'’-]*[\p{L}\p{N}])?/gu;
const WORD_OR_MATHS = new RegExp(`\\$[^$\\n]+\\$|${WORD.source}`, "gu");
const WHOLE = "agent-tint-block";

const SKIPPED = ".draft-cite, .katex, code, pre, mark.agent-tint";

function textNodes(block: HTMLElement): Text[] {
  const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) => (node.parentElement?.closest(SKIPPED) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  const found: Text[] = [];
  while (walker.nextNode()) found.push(walker.currentNode as Text);
  return found;
}

// A whole word only: "a" in a range never tints the "a" inside "data".
function wordAt(data: string, word: string, offset: number): number {
  const finder = new RegExp(WORD.source, "gu");
  finder.lastIndex = offset;
  for (let found = finder.exec(data); found; found = finder.exec(data)) if (found[0] === word) return found.index;
  return -1;
}

interface Place {
  node: number;
  offset: number;
}

// The words a hidden author's word may stand among. One not found there is not shown on the page (a link's address),
// and looking further would pass over words that are to be marked.
const NEAR = 3;

function passWord(nodes: Text[], from: Place, word: string): void {
  let seen = 0;
  for (let index = from.node; index < nodes.length; index++) {
    const finder = new RegExp(WORD.source, "gu");
    finder.lastIndex = index === from.node ? from.offset : 0;
    for (let found = finder.exec(nodes[index]!.data); found; found = finder.exec(nodes[index]!.data)) {
      if (found[0] === word) {
        from.node = index;
        from.offset = finder.lastIndex;
        return;
      }
      if (++seen === NEAR) return;
    }
  }
}

function wrapWord(nodes: Text[], from: Place, word: string, range: Tinted): void {
  for (let index = from.node; index < nodes.length; index++) {
    const node = nodes[index]!;
    const at = wordAt(node.data, word, index === from.node ? from.offset : 0);
    if (at === -1) continue;
    const rest = node.splitText(at);
    const after = rest.splitText(word.length);
    const mark = document.createElement("mark");
    mark.className = "agent-tint";
    mark.title = range.title;
    if (range.hue) mark.dataset.hue = String(range.hue);
    rest.replaceWith(mark);
    mark.append(rest);
    nodes.splice(index, 1, node, after);
    from.node = index + 1;
    from.offset = 0;
    return;
  }
}

function markWhole(element: HTMLElement | undefined, range?: Tinted): void {
  if (!element || !range) return;
  element.classList.add(WHOLE);
  element.setAttribute("title", range.title);
  if (range.hue) element.dataset.hue = String(range.hue);
}

const squeezed = (tex: string): string => tex.replace(/\s+/g, "");

// By the TeX each one was drawn from, in order, so maths the person wrote beside it is passed over.
function markMaths(drawn: HTMLElement[], tex: string, range?: Tinted): void {
  const at = drawn.findIndex((found) => squeezed(found.querySelector("annotation")!.textContent!) === squeezed(tex));
  if (at === -1) return;
  markWhole(drawn[at], range);
  drawn.splice(0, at + 1);
}

export function clearTint(root: HTMLElement): void {
  for (const element of root.querySelectorAll(`.${WHOLE}`)) {
    element.classList.remove(WHOLE);
    if (!element.classList.length) element.removeAttribute("class");
    element.removeAttribute("title");
    element.removeAttribute("data-hue");
  }
  for (const mark of root.querySelectorAll("mark.agent-tint")) {
    const parent = mark.parentNode!;
    mark.replaceWith(...mark.childNodes);
    parent.normalize();
  }
}

// Each block owns the source lines from its own `data-line` up to the next block's; a range's words are wrapped in
// order, so a repeated word is matched where the range puts it, not at its first sight. The words of an author not in
// `shown` are walked past for the same reason.
export function applyTint(root: HTMLElement, ranges: readonly Tinted[], shown: readonly string[]): void {
  clearTint(root);
  for (const range of ranges.filter((each) => each.kind !== "word" && shown.includes(each.author))) {
    markWhole([...root.querySelectorAll<HTMLElement>(`[data-line="${range.line}"]`)].at(-1), range);
  }
  const blocks = [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
  blocks.forEach((block, index) => {
    const start = Number(block.dataset.line);
    const end = index + 1 < blocks.length ? Number(blocks[index + 1]!.dataset.line) : Infinity;
    const nodes = textNodes(block);
    const maths = [...block.querySelectorAll<HTMLElement>(".katex")];
    const from = { node: 0, offset: 0 };
    for (const range of ranges.filter((each) => each.kind === "word" && each.line >= start && each.line < end)) {
      const marked = shown.includes(range.author) ? range : undefined;
      for (const word of range.text.match(WORD_OR_MATHS) ?? []) {
        if (word.startsWith("$")) markMaths(maths, word.slice(1, -1), marked);
        else if (marked) wrapWord(nodes, from, word, marked);
        else passWord(nodes, from, word);
      }
    }
  });
}
