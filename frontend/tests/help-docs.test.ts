// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { buildHelp, HELP_CAP, helpDocs, sizeLine } from "../build/help-docs";
import { readNav, slugOf } from "../build/help-nav";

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
  "README.md": "# Home\n\nRead [the survey tutorial](docs/WRITE-A-SURVEY.md) and [the policy](docs/SECURITY.md).",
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

describe("buildHelp", () => {
  it("writes the contents, one fragment per page and each image once, under help/", () => {
    const files = buildHelp(repo(DOCS));
    expect(files.map((file) => file.fileName)).toEqual([
      "help/index.json",
      "help/readme.html",
      "help/write-a-survey.html",
      "help/book-outline.html",
      "help/docs/diagrams/svg/plan.svg",
      "help/docs/images/fig.png",
    ]);
    expect(JSON.parse(String(files[0]?.source))[0]).toEqual({ title: "Home", slug: "readme" });
    expect(String(files[1]?.source)).toContain('data-help="write-a-survey"');
    expect(String(files[1]?.source)).toContain('href="https://github.com/prasadtalasila/chitragupta/blob/v7.8.9/docs/SECURITY.md"');
    expect(Buffer.from(files[5]?.source as Uint8Array).toString()).toBe("PNG");
  });

  it("reads the version from a pyproject.toml with Windows line endings", () => {
    const files = buildHelp(repo({ ...DOCS, "pyproject.toml": PYPROJECT.replaceAll("\n", "\r\n") }));
    expect(String(files[1]?.source)).toContain("/blob/v7.8.9/docs/SECURITY.md");
  });

  it.each([
    ["[project]\nname = \"x\"\n\n[tool.x]\nversion = \"1.0\"\n"],
    ["[tool.x]\nversion = \"1.0\"\n"],
  ])("fails when pyproject.toml's [project] names no version: %j", (text) => {
    expect(() => buildHelp(repo({ ...DOCS, "pyproject.toml": text }))).toThrow("pyproject.toml names no version in [project]");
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
    expect(emitFile).toHaveBeenCalledTimes(6);
    expect(emitFile).toHaveBeenCalledWith(expect.objectContaining({ type: "asset", fileName: "help/index.json" }));
    expect(log).toHaveBeenCalledWith(expect.stringMatching(/^Help: 6 files, \d+ B, cap \d+ B\.$/));
  });
});
