import markdownIt, { type Env as MarkdownEnv, type MarkdownIt, type StateBlock, type StateCore, type StateInline, type Token } from "markdown-it";

import { NOT_EMAIL, PANDOC_KEY, stopped } from "./bareCites";
import { locateCites, metaOf } from "./citePlaces";
import { lineAttr, mathPlugin } from "./math";

export type Figure = { kind: "image"; url: string } | { kind: "text"; text: string } | { kind: "absent" };

export interface ReadContext {
  titles: Readonly<Record<string, string>>;
  unknown: ReadonlySet<string>;
  // By the path the draft names, relative to its folder; a path not here is still loading.
  figures: Readonly<Record<string, Figure>>;
  marked?: string;
  // Read view with an active host for its citekeys: a bare @key is a chip as well, and the host shows the title of
  // each key that has a place.
  bare?: boolean;
  untitled?: boolean;
  // How many more levels down headings are announced, where the text sits under a heading of the page.
  lower?: number;
  // The text is kept evidence: each of its fields starts a line, its name set apart.
  fields?: boolean;
}

interface Env extends MarkdownEnv {
  context: ReadContext;
  wanted: Set<string>;
  // The lines of the figure caption being drawn.
  caption?: string;
}

const IMAGE = /\.(png|jpe?g|svg)$/i;
const ALIGN = /^text-align:(left|center|right)$/;
const MARKER = /^<!--\s*figure:\s*(\S+?)\s*-->\s*$/;
// The core's citekey grammar: its letters and digits are Unicode's, as pandoc's are.
const CITEKEY = new RegExp(`@(${PANDOC_KEY})`, "gu");
const OPENS = new RegExp(`@${PANDOC_KEY}`, "u");
const BARE = new RegExp(`${NOT_EMAIL}@(${PANDOC_KEY})`, "uy");
const FIELD = /^(relevance|claim|quote|support|figures \([^)]*\)):\s*/;
const EXPLICIT = /\s*\{#([^\s}]+)[^}]*\}\s*$/;

export function twinOf(path: string): string {
  return `${path.replace(/\.tex$/i, "")}.txt`;
}

const ENTITIES: Readonly<Record<string, string>> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };

export function escapeHtml(text: string): string {
  return text.replace(/[&<>"]/g, (found) => ENTITIES[found]!);
}

// The key itself, focusable, with the paper's title from the ledger said beside it and shown on hover and focus.
export function chip(key: string, context: ReadContext, at?: string): string {
  const title = context.titles[key];
  const unknown = context.unknown.has(key);
  const said = [title, unknown && "not a parsed paper in your corpus"].filter(Boolean).map((part) => `, ${escapeHtml(String(part))}`).join("");
  const mark = (unknown ? " data-unknown" : "") + (key === context.marked ? " data-marked" : "") + (at ? ` data-at="${at}"` : "");
  const tip = context.untitled && at ? "" : `<span class="draft-cite-tip" aria-hidden="true">${escapeHtml(title ?? key)}</span>`;
  return `<span class="draft-cite" data-citekey="${escapeHtml(key)}"${mark}><button type="button" class="draft-cite-key">${escapeHtml(key)}<span class="sr-only">${said}</span></button>${tip}</span>`;
}

function hosted(state: StateInline): boolean {
  return !!(state.env as Env).context.bare;
}

function citations(state: StateInline, silent: boolean): boolean {
  const { src, pos } = state;
  if (src[pos] !== "[" || src[pos + 1] === "^") return false;
  const end = src.indexOf("]", pos);
  const inside = end === -1 ? "" : src.slice(pos + 1, end);
  // Silent inside a link's text, so the link's own bracket count sees the citation's brackets.
  if (silent || !inside.includes("@") || inside.includes("[") || !OPENS.test(inside) || src[end + 1] === "(") return false;
  // Read as other text is, so a key in code is code, and the rest are bare keys.
  if (hosted(state) && inside.includes("`")) return false;
  const token = state.push("draft_cites", "", 0);
  token.content = inside;
  token.meta = { from: pos + 1 };
  state.pos = end + 1;
  return true;
}

// An escaped @ never comes here: the escape rule has taken it.
function bareCitation(state: StateInline, silent: boolean): boolean {
  const { src, pos } = state;
  BARE.lastIndex = pos;
  const found = hosted(state) ? BARE.exec(src) : null;
  if (!found || (src[pos - 1] === "." && stopped(src.slice(0, pos)))) return false;
  if (!silent) {
    const token = state.push("draft_cite", "", 0);
    token.content = found[1]!;
    token.meta = { from: pos };
  }
  state.pos = pos + found[0].length;
  return true;
}

function comment(state: StateInline, silent: boolean): boolean {
  if (!state.src.startsWith("<!--", state.pos)) return false;
  const end = state.src.indexOf("-->", state.pos);
  if (end === -1) return false;
  if (!silent) state.push("draft_hidden", "", 0);
  state.pos = end + 3;
  return true;
}

function lineOf(state: StateBlock, line: number): string {
  return state.src.slice(state.bMarks[line]! + state.tShift[line]!, state.eMarks[line]);
}

// A figure marker and its caption below it; any other comment is the author's note and is not shown.
function hidden(state: StateBlock, start: number, last: number, silent: boolean): boolean {
  const first = lineOf(state, start);
  if (!first.startsWith("<!--")) return false;
  if (silent) return true;
  const marker = MARKER.exec(first);
  let line = start;
  if (marker) {
    while (line + 1 < last && !state.isEmpty(line + 1)) line += 1;
    const token = state.push("draft_figure", "figure", 0);
    token.meta = { path: twinOf(marker[1]!), caption: [...Array(line - start).keys()].map((at) => lineOf(state, start + at + 1)).join(" ") };
    token.map = [start, line + 1];
  } else {
    while (line + 1 < last && !lineOf(state, line).includes("-->")) line += 1;
  }
  state.line = line + 1;
  return true;
}

function alignAndNumber(state: StateCore): void {
  for (const token of state.tokens) {
    if (token.type === "th_open" || token.type === "td_open") {
      const align = ALIGN.exec(String(token.attrGet("style") ?? ""))?.[1];
      token.attrs = null;
      if (align) token.attrSet("class", `align-${align}`);
    }
    if (token.map && token.nesting !== -1 && token.type !== "draft_figure") token.attrSet("data-line", String(token.map[0] + 1));
  }
}

function explicitAnchors(state: StateCore): void {
  state.tokens.forEach((token, index) => {
    const inline = state.tokens[index + 1];
    const found = token.type === "heading_open" ? EXPLICIT.exec(inline!.content) : null;
    if (!found) return;
    token.attrSet("data-anchor", found[1]!);
    inline!.content = inline!.content.slice(0, found.index);
  });
}

// Pandoc's auto identifier, so a link written for the rendered document finds its heading here too.
function slug(text: string): string {
  const kept = text.toLowerCase().replace(/[^\p{L}\p{N}_.\s-]/gu, "").trim().replace(/\s+/g, "-");
  return kept.replace(/^\P{L}+/u, "") || "section";
}

function autoAnchors(state: StateCore): void {
  const used = new Set<string>();
  state.tokens.forEach((token, index) => {
    if (token.type !== "heading_open") return;
    const children = state.tokens[index + 1]!.children!;
    const base = (token.attrGet("data-anchor") as string | null) ?? slug(children.filter((child) => ["text", "code_inline", "draft_cite"].includes(child.type)).map((child) => child.content).join(""));
    let anchor = base;
    for (let count = 1; used.has(anchor); count += 1) anchor = `${base}-${count}`;
    used.add(anchor);
    token.attrSet("data-anchor", anchor);
  });
}

// The screen's own heading is the page's h1, so a document's are announced one level below what they look like.
function announceLower(state: StateCore): void {
  const by = 1 + ((state.env as Env).context.lower ?? 0);
  for (const token of state.tokens) {
    if (token.type === "heading_open") token.attrSet("aria-level", String(Math.min(Number(token.tag.slice(1)) + by, 6)));
  }
}

function evidenceFields(state: StateCore): void {
  if (!(state.env as Env).context.fields) return;
  for (const { children } of state.tokens) {
    children?.forEach((child, index) => {
      const before = children[index - 1];
      const found = child.type === "text" && (!before || before.type === "softbreak") ? FIELD.exec(child.content) : null;
      if (!found) return;
      if (before) before.type = "hardbreak";
      child.type = "draft_field";
      child.meta = { name: found[1]!, rest: child.content.slice(found[0].length) };
    });
  }
}

function figureBody(path: string, env: Env, block: boolean): string {
  const found = env.context.figures[path];
  if (found === undefined) {
    env.wanted.add(path);
    return `<span class="draft-figure-wait">Loading the figure…</span>`;
  }
  if (found.kind === "image") return `<img src="${escapeHtml(found.url)}" alt="">`;
  if (found.kind === "text") return block ? `<pre>${escapeHtml(found.text)}</pre>` : `<span class="draft-figure-twin">${escapeHtml(found.text)}</span>`;
  return "";
}

function image(token: Token, env: Env): string {
  const src = String(token.attrGet("src"));
  const alt = escapeHtml(token.content);
  const file = escapeHtml(src.slice(src.lastIndexOf("/") + 1));
  const local = !/^[a-z][a-z0-9+.-]*:|^\/|^\\/i.test(src) && !src.split("/").includes("..");
  if (!local) return `<span class="draft-figure-file">${alt} <code>${escapeHtml(src)}</code></span>`;
  if (IMAGE.test(src)) {
    const body = figureBody(src, env, false);
    return body.startsWith("<img") ? body.replace('alt=""', () => `alt="${alt}"`) : `<span class="draft-figure-file">${body}${alt} <code>${file}</code></span>`;
  }
  if (/\.tex$/i.test(src)) return `<span class="draft-figure-file">${figureBody(twinOf(src), env, false)}${alt}</span>`;
  return `<span class="draft-figure-file">${alt} <code>${file}</code></span>`;
}

export function createRenderer(): MarkdownIt {
  const md = markdownIt({ html: false, linkify: false });
  md.use(mathPlugin);
  md.block.ruler.before("fence", "draft_hidden", hidden, { alt: ["paragraph"] });
  md.inline.ruler.before("link", "draft_cites", citations);
  md.inline.ruler.before("escape", "draft_hidden", comment);
  md.inline.ruler.push("draft_cite", bareCitation);
  md.core.ruler.before("inline", "draft_explicit_anchors", explicitAnchors);
  md.core.ruler.after("inline", "draft_anchors", autoAnchors);
  md.core.ruler.after("inline", "draft_levels", announceLower);
  md.core.ruler.after("inline", "draft_places", locateCites);
  md.core.ruler.push("draft_fields", evidenceFields);
  md.core.ruler.push("draft_lines", alignAndNumber);
  md.renderer.rules.draft_field = (tokens, index) => {
    const { name, rest } = tokens[index]!.meta as { name: string; rest: string };
    return `<span class="draft-field">${escapeHtml(name)}</span> ${escapeHtml(rest)}`;
  };
  md.renderer.rules.draft_hidden = () => "";
  md.renderer.rules.draft_cites = (tokens, index, _options, env) => {
    const inside = tokens[index]!.content;
    const { locate } = metaOf(tokens[index]!);
    let html = "";
    let from = 0;
    for (const found of inside.matchAll(CITEKEY)) {
      html += escapeHtml(inside.slice(from, found.index)) + chip(found[1]!, (env as Env).context, locate(found.index));
      from = found.index + found[0].length;
    }
    return `[${html}${escapeHtml(inside.slice(from))}]`;
  };
  md.renderer.rules.draft_cite = (tokens, index, _options, env) => chip(tokens[index]!.content, (env as Env).context, metaOf(tokens[index]!).locate(0));
  md.renderer.rules.draft_figure = (tokens, index, _options, env) => {
    const token = tokens[index]!;
    const meta = token.meta as { path: string; caption: string };
    (env as Env).caption = `${token.map![0] + 2}-${token.map![1]}`;
    const caption = meta.caption ? `<figcaption>${md.renderInline(meta.caption, env)}</figcaption>` : "";
    return `<figure class="draft-figure"${lineAttr(token.map!)}>${figureBody(meta.path, env as Env, true)}${caption}</figure>\n`;
  };
  md.renderer.rules.image = (tokens, index, _options, env) => image(tokens[index]!, env as Env);
  // An in-app link is a hash route; any other leaves the webapp, so it gets a tab of its own and no opener.
  md.renderer.rules.link_open = (tokens, index, options, _env, self) => {
    const token = tokens[index]!;
    if (!String(token.attrGet("href")).startsWith("#")) {
      token.attrSet("target", "_blank");
      token.attrSet("rel", "noopener noreferrer");
    }
    return self.renderToken(tokens, index, options);
  };
  const fence = md.renderer.rules.fence!;
  // The block's own element carries its line, as every other block's does, so the arrows and scroll sync find it.
  md.renderer.rules.fence = (tokens, index, options, env, self) => {
    const token = tokens[index]!;
    const line = token.attrGet("data-line")!;
    token.attrs = token.attrs!.filter(([name]) => name !== "data-line");
    return fence(tokens, index, options, env, self).replace(/^<pre/, () => `<pre data-line="${line}"`);
  };
  // A table wider than the pane scrolls in a box of its own, which Tab reaches: the block is in the tab order only at times.
  md.renderer.rules.table_open = (tokens, index) => `<div data-line="${tokens[index]!.attrGet("data-line")}"><div class="help-table" tabindex="0" role="region" aria-label="Table"><table>\n`;
  md.renderer.rules.table_close = () => "</table></div></div>\n";
  return md;
}

export interface Rendered {
  html: string;
  wanted: string[];
}

export function renderMarkdown(md: MarkdownIt, source: string, context: ReadContext): Rendered {
  const env: Env = { context, wanted: new Set() };
  const html = md.render(source, env);
  return { html, wanted: [...env.wanted] };
}
