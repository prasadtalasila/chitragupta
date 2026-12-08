// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { buildHelp, HELP_CAP, helpDocs, sizeLine } from "../build/help-docs";
import { readNav, slugOf, WEBAPP_SECTION, webappFirst } from "../build/help-nav";

const MKDOCS = `
markdown_extensions:
  - toc:
      slugify: !!python/object/apply:pymdownx.slugs.slugify {kwds: {case: lower}}
  - pymdownx.superfences:
      custom_fences:
        - format: !!python/name:pymdownx.superfences.fence_code_format
nav:
  - Home: README.md
  - Writing:
      - "Tutorial: a survey": docs/WRITE-A-SURVEY.md
      - Book:
          - Outline: docs/book/OUTLINE.md
`;

let roots: string[] = [];

function repo(files: Record<string, string>): string {
  const root = mkdtempSync(path.join(tmpdir(), "help-docs-"));
  roots.push(root);
  for (const [name, text] of Object.entries(files)) {
    const file = path.join(root, ...name.split("/"));
    mkdirSync(path.dirname(file), { recursive: true });
    writeFileSync(file, text);
  }
  return root;
}

const PYPROJECT = '[project]\nname = "chitragupta-cli"\nversion = "7.8.9"\n\n[tool.x]\nversion = "0.0.1"\n';

const DOCS = {
  "mkdocs.yml": MKDOCS,
  "pyproject.toml": PYPROJECT,
  "README.md":
    "# Home\n\nRead [the survey tutorial](docs/WRITE-A-SURVEY.md), [the policy](docs/SECURITY.md#-local-webapp) and [the code](chitragupta/x.py).",
  "docs/SECURITY.md": "# 🔐 Security\n\n## 🖥 Local webapp\n\nSee [why](https://github.com/prasadtalasila/chitragupta/blob/main/SOUL.md#why).",
  "SOUL.md":
    "# Soul\n\n## Why\n\nBack [home](README.md), [the plan](plans/1-x.md#gone), [the results](bench/RESULTS.md) and [a draft](docs/examples/sample-project/content/drafts/a.md).",
  "plans/1-x.md": "# Plan\n\n[missing](GONE.md)",
  "docs/README.md": "# Docs index",
  "docs/WRITE-A-SURVEY.md": "# Survey\n\n![A figure](images/fig.png)\n\n![Again](images/fig.png)",
  "docs/images/fig.png": "PNG",
  "docs/book/OUTLINE.md": "# Outline\n\n<!-- diagram: plan -->\n```mermaid\nflowchart\n```",
  "docs/diagrams/svg/plan.svg": "<svg/>",
};

afterEach(() => {
  for (const root of roots) rmSync(root, { recursive: true, force: true });
  roots = [];
});

describe("slugOf", () => {
  it.each([
    ["README.md", "readme"],
    ["docs/WRITE-A-SURVEY.md", "write-a-survey"],
    ["docs/book/OUTLINE.md", "book-outline"],
    ["docs/writing-standards/genres/README.md", "writing-standards-genres-readme"],
  ])("names %s %s", (file, slug) => {
    expect(slugOf(file)).toBe(slug);
  });
});

describe("readNav", () => {
  it("reads the docs site's nav into titled entries and pages, past the Python tags", () => {
    const { entries, pages } = readNav(MKDOCS);
    expect(entries).toEqual([
      { title: "Home", slug: "readme" },
      {
        title: "Writing",
        children: [
          { title: "Tutorial: a survey", slug: "write-a-survey" },
          { title: "Book", children: [{ title: "Outline", slug: "book-outline" }] },
        ],
      },
    ]);
    expect(pages.map((page) => page.path)).toEqual(["README.md", "docs/WRITE-A-SURVEY.md", "docs/book/OUTLINE.md"]);
  });

  it.each([
    ["site_name: x\n", "mkdocs.yml has no nav list"],
    ["nav:\n  - README.md\n", "an unexpected nav entry"],
    ["nav:\n  - Home: README.md\n    Other: X.md\n", "an unexpected nav entry"],
    ["nav:\n  - Site: https://example.org\n", "an unexpected nav entry"],
    ["nav:\n  - A: docs/A-B.md\n  - B: docs/a/b.md\n", "two pages share the slug a-b"],
  ])("refuses %j", (text, message) => {
    expect(() => readNav(text)).toThrow(message);
  });
});

describe("webappFirst", () => {
  const home = { title: "Home", slug: "readme" };
  const writing = { title: "Writing", children: [{ title: "Survey", slug: "write-a-survey" }] };
  const webapp = { title: WEBAPP_SECTION, children: [{ title: "Overview", slug: "web-readme" }] };

  it("puts the webapp's section first and keeps the rest in the site's order", () => {
    expect(webappFirst([home, writing, webapp])).toEqual([webapp, home, writing]);
  });

  it("keeps the site's order when there is no such section", () => {
    expect(webappFirst([home, writing])).toEqual([home, writing]);
  });

  it("moves no page that happens to carry the section's title", () => {
    const page = { title: WEBAPP_SECTION, slug: "web-readme" };
    expect(webappFirst([home, page])).toEqual([home, page]);
  });
});

describe("buildHelp", () => {
  it("writes the contents, one fragment per page and each image once, under help/", () => {
    const files = buildHelp(repo(DOCS));
    expect(files.map((file) => file.fileName)).toEqual([
      "help/index.json",
      "help/readme.html",
      "help/write-a-survey.html",
      "help/book-outline.html",
      "help/soul.html",
      "help/security.html",
      "help/docs/diagrams/svg/plan.svg",
      "help/docs/images/fig.png",
    ]);
    expect(JSON.parse(String(files[0]?.source))[0]).toEqual({ title: "Home", slug: "readme" });
    expect(String(files[1]?.source)).toContain('data-help="write-a-survey"');
    expect(String(files[1]?.source)).toContain('<a href="#/?help=security" data-help="security" data-at="-local-webapp">');
    expect(String(files[1]?.source)).toContain('href="https://github.com/prasadtalasila/chitragupta/blob/v7.8.9/chitragupta/x.py"');
    expect(String(files[5]?.source)).toContain('<a href="#/?help=soul" data-help="soul" data-at="why">');
    expect(Buffer.from(files[7]?.source as Uint8Array).toString()).toBe("PNG");
  });

  it("lists the webapp's section first in the contents, as Help opens on it", () => {
    const mkdocs = `${MKDOCS}  - ${WEBAPP_SECTION}:\n      - Overview: docs/web/README.md\n`;
    const files = buildHelp(repo({ ...DOCS, "mkdocs.yml": mkdocs, "docs/web/README.md": "# The webapp" }));
    const contents = JSON.parse(String(files[0]?.source));
    expect(contents[0]).toEqual({ title: WEBAPP_SECTION, children: [{ title: "Overview", slug: "web-readme" }] });
    expect(contents[1]).toEqual({ title: "Home", slug: "readme" });
  });

  it("reads the version from a pyproject.toml with Windows line endings", () => {
    const files = buildHelp(repo({ ...DOCS, "pyproject.toml": PYPROJECT.replaceAll("\n", "\r\n") }));
    expect(String(files[1]?.source)).toContain("/blob/v7.8.9/chitragupta/x.py");
  });

  it.each([
    ["[project]\nname = \"x\"\n\n[tool.x]\nversion = \"1.0\"\n"],
    ["[tool.x]\nversion = \"1.0\"\n"],
  ])("fails when pyproject.toml's [project] names no version: %j", (text) => {
    expect(() => buildHelp(repo({ ...DOCS, "pyproject.toml": text }))).toThrow("pyproject.toml names no version in [project]");
  });

  it("builds each linked document outside the nav, listed under Other documents, and the documents those link to", () => {
    const files = buildHelp(repo(DOCS));
    expect(JSON.parse(String(files[0]?.source)).at(-1)).toEqual({
      title: "Other documents",
      children: [
        { title: "SOUL.md", slug: "soul" },
        { title: "docs/SECURITY.md", slug: "security" },
      ],
    });
  });

  it("sends a link to a plan, a bench document or an example output to the tag, and builds no page for it", () => {
    const files = buildHelp(repo(DOCS));
    const soul = String(files.find((file) => file.fileName === "help/soul.html")?.source);
    for (const file of ["plans/1-x.md#gone", "bench/RESULTS.md", "docs/examples/sample-project/content/drafts/a.md"]) {
      expect(soul).toContain(`href="https://github.com/prasadtalasila/chitragupta/blob/v7.8.9/${file}" target="_blank"`);
    }
    expect(files.map((file) => file.fileName).filter((name) => name.endsWith(".html"))).toEqual([
      "help/readme.html",
      "help/write-a-survey.html",
      "help/book-outline.html",
      "help/soul.html",
      "help/security.html",
    ]);
  });

  it("opens a link to SOUL.md and to a docs page outside the nav in the sheet", () => {
    const files = buildHelp(repo(DOCS));
    const readme = String(files.find((file) => file.fileName === "help/readme.html")?.source);
    const security = String(files.find((file) => file.fileName === "help/security.html")?.source);
    expect(readme).toContain('<a href="#/?help=security" data-help="security" data-at="-local-webapp">the policy</a>');
    expect(security).toContain('<a href="#/?help=soul" data-help="soul" data-at="why">why</a>');
  });

  it("adds no group when every linked document is in the nav", () => {
    const files = buildHelp(repo({ ...DOCS, "README.md": "# Home\n\n[the survey](docs/WRITE-A-SURVEY.md)" }));
    expect(JSON.parse(String(files[0]?.source)).map((entry: { title: string }) => entry.title)).toEqual(["Home", "Writing"]);
  });

  it("gives a linked document whose short slug is taken its whole path as its slug", () => {
    const files = buildHelp(repo({ ...DOCS, "SOUL.md": "# Soul\n\n## Why\n\nSee [the index](docs/README.md)." }));
    expect(files.map((file) => file.fileName)).toContain("help/docs-readme.html");
    expect(String(files.find((file) => file.fileName === "help/soul.html")?.source)).toContain('data-help="docs-readme"');
  });

  it("fails on two documents with one slug", () => {
    const docs = { ...DOCS, "SOUL.md": "# Soul\n\n## Why\n\n[a](docs/README.md) [b](docs-readme.md)", "docs-readme.md": "# B" };
    expect(() => buildHelp(repo(docs))).toThrow("two documents share the slug docs-readme: docs/README.md, docs-readme.md");
  });

  it("fails on a link to a document the repository does not hold", () => {
    const root = repo({ ...DOCS, "SOUL.md": "# Soul\n\n## Why\n\n[gone](docs/GONE.md)" });
    expect(() => buildHelp(root)).toThrow("SOUL.md links to docs/GONE.md, which the repository does not hold");
  });

  it("fails on a link to a heading its document does not have, naming every one", () => {
    const root = repo({ ...DOCS, "SOUL.md": "# Soul\n\n[a](README.md#nowhere) [b](#gone)" });
    expect(() => buildHelp(root)).toThrow(
      "links to headings that do not exist: SOUL.md -> readme#nowhere; SOUL.md -> soul#gone; docs/SECURITY.md -> soul#why",
    );
  });

  it("fails on an image the repository does not hold", () => {
    const root = repo({ ...DOCS, "docs/images/fig.png": "" });
    rmSync(path.join(root, "docs", "images", "fig.png"));
    expect(() => buildHelp(root)).toThrow("fig.png");
  });

  it("fails when the help folder outgrows its cap", () => {
    const root = repo(DOCS);
    const total = buildHelp(root).reduce((sum, file) => sum + Buffer.byteLength(file.source), 0);
    expect(() => buildHelp(root, total)).not.toThrow();
    expect(() => buildHelp(root, total - 1)).toThrow(`help/ holds ${total} B, over its cap of ${total - 1} B`);
    expect(HELP_CAP).toBeGreaterThan(0);
  });
});

describe("sizeLine", () => {
  it("states the folder's size and cap", () => {
    expect(sizeLine([{ fileName: "help/a", source: "abc" }, { fileName: "help/b", source: new Uint8Array(2) }], 10)).toBe(
      "Help: 2 files, 5 B, cap 10 B.",
    );
  });
});

describe("helpDocs", () => {
  it("emits every help file into the build, for builds only", () => {
    const plugin = helpDocs(repo(DOCS));
    const emitFile = vi.fn();
    const log = vi.spyOn(console, "log").mockImplementation(() => {});
    (plugin.generateBundle as (this: unknown) => void).call({ emitFile });
    expect(plugin.apply).toBe("build");
    expect(emitFile).toHaveBeenCalledTimes(8);
    expect(emitFile).toHaveBeenCalledWith(expect.objectContaining({ type: "asset", fileName: "help/index.json" }));
    expect(log).toHaveBeenCalledWith(expect.stringMatching(/^Help: 8 files, \d+ B, cap \d+ B\.$/));
  });
});
