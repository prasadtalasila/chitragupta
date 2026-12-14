import { reactive } from "vue";

import { retention } from "@/api/reads";
import { loadProblem } from "@/api/problems";

export interface Tinted {
  line: number;
  text: string;
  title: string;
}

interface TintState {
  on: boolean;
  ranges: Tinted[];
  problem: string;
}

const states = reactive<Record<string, TintState>>({});

export function tintOf(draft: string): TintState {
  return (states[draft] ??= { on: false, ranges: [], problem: "" });
}

export async function toggleTint(draft: string): Promise<void> {
  const state = tintOf(draft);
  if (state.on) {
    state.on = false;
    return;
  }
  try {
    const payload = await retention(draft);
    const skills = Object.fromEntries(payload.runs.map((run) => [run.run, run.skill]));
    state.ranges = payload.tint.map((range) => ({ line: range.line, text: range.text, title: `Untouched since ${skills[range.run]!} wrote it` }));
    state.problem = "";
    state.on = true;
  } catch (error) {
    state.problem = loadProblem(error, "list") ?? "The server is not answering.";
  }
}

// The words `review retention` counts, so markup between them in a range never has to match.
const WORD = /[\p{L}\p{N}](?:[\p{L}\p{N}_'’-]*[\p{L}\p{N}])?/gu;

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

function wrapWord(nodes: Text[], from: { node: number; offset: number }, word: string, title: string): void {
  for (let index = from.node; index < nodes.length; index++) {
    const node = nodes[index]!;
    const at = wordAt(node.data, word, index === from.node ? from.offset : 0);
    if (at === -1) continue;
    const rest = node.splitText(at);
    const after = rest.splitText(word.length);
    const mark = document.createElement("mark");
    mark.className = "agent-tint";
    mark.title = title;
    rest.replaceWith(mark);
    mark.append(rest);
    nodes.splice(index, 1, node, after);
    from.node = index + 1;
    from.offset = 0;
    return;
  }
}

export function clearTint(root: HTMLElement): void {
  for (const mark of root.querySelectorAll("mark.agent-tint")) {
    const parent = mark.parentNode!;
    mark.replaceWith(...mark.childNodes);
    parent.normalize();
  }
}

// Each block owns the source lines from its own `data-line` up to the next block's; a range's words are wrapped in
// order, so a repeated word is matched where the range puts it, not at its first sight.
export function applyTint(root: HTMLElement, ranges: readonly Tinted[]): void {
  clearTint(root);
  const blocks = [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
  blocks.forEach((block, index) => {
    const start = Number(block.dataset.line);
    const end = index + 1 < blocks.length ? Number(blocks[index + 1]!.dataset.line) : Infinity;
    const nodes = textNodes(block);
    const from = { node: 0, offset: 0 };
    for (const range of ranges.filter((each) => each.line >= start && each.line < end)) {
      for (const word of range.text.match(WORD) ?? []) wrapWord(nodes, from, word, range.title);
    }
  });
}
