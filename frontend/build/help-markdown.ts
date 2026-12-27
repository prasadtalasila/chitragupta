import { posix } from "node:path";

import markdownIt, { type Env as MarkdownEnv, type MarkdownIt, type StateCore, type Token } from "markdown-it";

const REPO = "https://github.com/prasadtalasila/chitragupta/blob/";
// Docs write these out in full; the built Help points them at the installed version's tag instead.
const AT_MAIN = `${REPO}main/`;
const AT_ANY_REF = /^https:\/\/github\.com\/prasadtalasila\/chitragupta\/blob\/[^/]+\/([^?#]*)(?:\?[^#]*)?(?:#(.*))?$/;

// Documents Help does not build: a link to one goes to the installed version's tag, as any other file's does.
const EXCLUDED = [
  "plans/",
  "bench/",
  "docs/examples/sample-project/content/",
  "docs/examples/codex/content/",
  "docs/examples/opencode/content/",
  "docs/technical-repertoire/",
];

function excluded(file: string): boolean {
  return EXCLUDED.some((prefix) => file.startsWith(prefix));
}

export interface Source {
  path: string;
  slug: string;
  slugs: ReadonlyMap<string, string>;
  // The installed version, whose release tag a link outside the docs site points at.
  version: string;
}

export interface Anchor {
  from: string;
  slug: string;
  at: string;
}

interface Env extends MarkdownEnv {
  source: Source;
  assets: Set<string>;
  headings: Map<string, number>;
  anchors: Anchor[];
}

const OUTSIDE = /^[a-z][a-z0-9+.-]*:|^\/\//i;
const NEW_TAB: [string, string][] = [
  ["target", "_blank"],
  ["rel", "noopener noreferrer"],
];
const DIAGRAM = /^<!--\s*diagram:\s*([\w-]+)\s*-->\s*$/;
const ALIGN = /^text-align:(left|center|right)$/;

export function anchorOf(text: string): string {
  return text.toLowerCase().replace(/[^\p{L}\p{M}\p{N}\p{Pc} -]/gu, "").replaceAll(" ", "-");
}

function inRepo(from: string, target: string): string {
  const resolved = target.startsWith("/") ? target.slice(1) : posix.join(posix.dirname(from), target);
  const file = posix.normalize(resolved);
  if (file.startsWith("../")) throw new Error(`${from}: ${file} points outside the repository`);
  return file;
}

// A Markdown file of this repository a link names, written relative or in full at any ref, and its heading.
function documentOf(from: string, href: string): { file: string; at: string | undefined } | null {
  const full = AT_ANY_REF.exec(href);
  if (full) return full[1]!.endsWith(".md") ? { file: full[1]!, at: full[2] } : null;
  const [file = "", at] = href.split("#");
  if (OUTSIDE.test(href) || !file.endsWith(".md")) return null;
  return { file: inRepo(from, file), at };
}

// Every document not excluded gets a page, so a link to one never falls back to GitHub.
function inSheet(token: Token, env: Env, file: string, at: string | undefined): void {
  const slug = env.source.slugs.get(file);
  if (slug === undefined) throw new Error(`${env.source.path} links to ${file}, a document Help has no page for`);
  token.attrSet("href", `#/?help=${slug}`);
  token.attrSet("data-help", slug);
  if (at === undefined) return;
  token.attrSet("data-at", at);
  env.anchors.push({ from: env.source.path, slug, at });
}

function setLink(token: Token, env: Env): void {
  const source = env.source;
  const href = String(token.attrGet("href"));
  const document = documentOf(source.path, href);
  if (document && !excluded(document.file)) return inSheet(token, env, document.file, document.at);
  if (OUTSIDE.test(href)) {
    if (href.startsWith(AT_MAIN)) token.attrSet("href", `${REPO}v${source.version}/${href.slice(AT_MAIN.length)}`);
    return void token.attrs?.push(...NEW_TAB);
  }
  const [file = "", at] = href.split("#");
  if (file === "") return inSheet(token, env, source.path, at);
  token.attrSet("href", `${REPO}v${source.version}/${inRepo(source.path, file)}${at === undefined ? "" : `#${at}`}`);
  token.attrs?.push(...NEW_TAB);
}

function setImage(token: Token, env: Env): void {
  const src = String(token.attrGet("src"));
  if (OUTSIDE.test(src)) {
    token.meta = { outside: src };
    return;
  }
  const file = inRepo(env.source.path, src);
  env.assets.add(file);
  token.attrSet("src", `help/${file}`);
}

function setAnchor(heading: Token, inline: Token, env: Env): void {
  const text = (inline.children as Token[]).map((child) => child.content).join("");
  const base = anchorOf(text);
  const seen = env.headings.get(base) ?? 0;
  env.headings.set(base, seen + 1);
  heading.attrSet("id", `help-${seen ? `${base}-${seen}` : base}`);
}

// markdown-it writes alignment as a style attribute, which style-src 'self' refuses.
function setAlignment(cell: Token): void {
  const align = ALIGN.exec(String(cell.attrGet("style") ?? ""))?.[1];
  cell.attrs = null;
  if (align) cell.attrSet("class", `align-${align}`);
}

function rewrite(state: StateCore): void {
  const env = state.env as Env;
  state.tokens.forEach((token, index) => {
    const next = state.tokens[index + 1];
    if (token.type === "heading_open") setAnchor(token, next as Token, env);
    if (token.type === "th_open" || token.type === "td_open") setAlignment(token);
    const diagram = token.type === "html_block" ? DIAGRAM.exec(token.content)?.[1] : undefined;
    if (diagram && next?.type === "fence" && next.info === "mermaid") next.meta = { diagram };
    for (const child of token.children ?? []) {
      if (child.type === "link_open") setLink(child, env);
      if (child.type === "image") setImage(child, env);
    }
  });
}

function textOfHtml(html: string): string {
  return html
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/<[^>]*>/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function renderer(): MarkdownIt {
  // Raw HTML is parsed only to be dropped: its text is kept, escaped, and its markup never reaches the page.
  const md = markdownIt({ html: true });
  md.core.ruler.push("help", rewrite);
  const { escapeHtml, unescapeAll } = md.utils;
  const rules = md.renderer.rules;
  // A block that scrolls sideways must take keyboard focus (axe-core's scrollable-region-focusable).
  const focusable = (rule: NonNullable<typeof rules.fence>): NonNullable<typeof rules.fence> =>
    (...args) => rule(...args).replace(/^<pre>/, '<pre tabindex="0">');
  const fence = focusable(rules.fence?.bind(rules) as NonNullable<typeof rules.fence>);
  rules.code_block = focusable(rules.code_block?.bind(rules) as NonNullable<typeof rules.code_block>);
  const image = rules.image?.bind(rules) as NonNullable<typeof rules.image>;
  rules.html_inline = () => "";
  rules.html_block = (tokens, index) => {
    const text = textOfHtml((tokens[index] as Token).content);
    return text ? `<p>${escapeHtml(unescapeAll(text))}</p>\n` : "";
  };
  rules.fence = (tokens, index, options, env, self) => {
    const diagram = (tokens[index]?.meta as { diagram?: string } | null)?.diagram;
    if (!diagram) return fence(tokens, index, options, env, self);
    const file = `docs/diagrams/svg/${diagram}.svg`;
    (env as Env).assets.add(file);
    return `<img src="help/${file}" alt="Diagram: ${escapeHtml(diagram.replaceAll("-", " "))}">\n`;
  };
  rules.image = (tokens, index, options, env, self) => {
    const token = tokens[index] as Token;
    const outside = (token.meta as { outside?: string } | null)?.outside;
    if (outside === undefined) return image(tokens, index, options, env, self);
    const text = escapeHtml(token.content || outside);
    return `<a href="${escapeHtml(outside)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
  };
  rules.table_open = () => '<div class="help-table" tabindex="0" role="region" aria-label="Table"><table>\n';
  rules.table_close = () => "</table></div>\n";
  return md;
}

const md = renderer();
const scanner = markdownIt({ html: true });

export function convert(markdown: string, source: Source): { html: string; assets: string[]; anchors: Anchor[] } {
  const env: Env = { source, assets: new Set(), headings: new Map(), anchors: [] };
  const html = md.render(markdown, env);
  return { html, assets: [...env.assets].sort(), anchors: env.anchors };
}

export function linkedDocuments(markdown: string, path: string): string[] {
  const files = new Set<string>();
  for (const token of scanner.parse(markdown, {})) {
    for (const child of token.children ?? []) {
      const found = child.type === "link_open" ? documentOf(path, String(child.attrGet("href"))) : null;
      if (found && !excluded(found.file)) files.add(found.file);
    }
  }
  return [...files];
}

const TAG = /<([a-zA-Z][\w-]*)([^>]*)>/g;
const ATTRIBUTE = /([^\s=/]+)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/g;
const ELEMENTS = new Set(["script", "style", "iframe", "object", "embed"]);

// Every literal "<" in a fragment opens a tag: markdown-it escapes text, so only tags are read here.
export function problemsIn(html: string): string[] {
  const problems: string[] = [];
  for (const [, name = "", attributes = ""] of html.matchAll(TAG)) {
    if (ELEMENTS.has(name.toLowerCase())) problems.push(`a <${name.toLowerCase()}> element`);
    for (const [, attribute = "", quoted = ""] of attributes.matchAll(ATTRIBUTE)) {
      const key = attribute.toLowerCase();
      const value = quoted.replace(/^["']|["']$/g, "");
      if (key === "style") problems.push("a style attribute");
      if (key.startsWith("on")) problems.push(`an ${key} attribute`);
      if (key === "src" && (OUTSIDE.test(value) || value.startsWith("/"))) problems.push(`src ${value} is not relative`);
    }
  }
  return problems;
}

export function assertClean(slug: string, html: string): void {
  const problems = problemsIn(html);
  if (problems.length) throw new Error(`help/${slug}.html: ${problems.join("; ")}`);
}
