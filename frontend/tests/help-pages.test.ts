// @vitest-environment node
import path from "node:path";

import { beforeAll, describe, expect, it } from "vitest";

import { buildHelp } from "../build/help-docs";
import { CORPUS_VIEWS } from "@/corpus/views";
import { CORPUS_HELP, helpFor, SCREEN_HELP, STEP_HELP } from "@/help/pages";
import { SCREENS } from "@/shell/screens";
import { CATALOGUE } from "@/workspace/catalogue";

const pages = new Map<string, string>();

beforeAll(() => {
  for (const { fileName, source } of buildHelp(path.join(import.meta.dirname, "..", ".."))) {
    if (fileName.endsWith(".html")) pages.set(fileName.slice("help/".length, -".html".length), String(source));
  }
});

const PLACES = [
  ...Object.keys(SCREENS).map((screen) => ({ name: `the ${screen} screen`, meta: { screen }, query: {} })),
  ...CORPUS_VIEWS.map((view) => ({ name: `Corpus › ${view.id}`, meta: { screen: "corpus", view: view.id }, query: {} })),
  ...CATALOGUE.map((step) => ({ name: `the ${step.id} step`, meta: { screen: "draft" }, query: { step: step.id } })),
];

describe("the current page's help", () => {
  it.each(PLACES)("is a heading that exists in the shipped guides for $name", ({ meta, query }) => {
    const { slug, at } = helpFor({ meta, query });
    expect(at).not.toBe("");
    expect(pages.get(slug), `no guide ${slug}`).toBeDefined();
    expect(pages.get(slug)!.includes(`id="help-${at}"`), `${slug} has no heading ${at}`).toBe(true);
  });

  it("names every Corpus view, draft step and other screen, and nothing that is gone", () => {
    expect(Object.keys(CORPUS_HELP).sort()).toEqual(CORPUS_VIEWS.map((view) => view.id).sort());
    expect(Object.keys(STEP_HELP).sort()).toEqual(CATALOGUE.map((step) => step.id).sort());
    expect([...Object.keys(SCREEN_HELP), "corpus", "draft"].sort()).toEqual(Object.keys(SCREENS).sort());
  });

  it("is the draft's own text where the address names no step or an unknown one", () => {
    const content = helpFor({ meta: { screen: "draft" }, query: { step: "content" } });
    expect(helpFor({ meta: { screen: "draft" }, query: {} })).toEqual(content);
    expect(helpFor({ meta: { screen: "draft" }, query: { step: "gone" } })).toEqual(content);
  });

  it("is the new page's where the address still names a merged step", () => {
    expect(helpFor({ meta: { screen: "draft" }, query: { step: "rollback" } })).toEqual(helpFor({ meta: { screen: "draft" }, query: { step: "versions" } }));
  });

  it("is the search's while Retrieval is open beside the outline, and there alone", () => {
    const at = (query: Record<string, string>) => helpFor({ meta: { screen: "draft" }, query }).at;
    expect(at({ step: "outline" })).toBe("-step-1-declare-your-own-structure");
    expect(at({ step: "outline", retrieval: "open" })).toBe("-step-3-search-the-corpus-for-a-section");
    expect(at({ step: "scope", retrieval: "open" })).toBe(at({ step: "scope" }));
  });

  it("opens the Citations graph at what your corpus cites", () => {
    expect(helpFor({ meta: { screen: "corpus", view: "citations-graph" }, query: {} })).toEqual({ slug: "web-explore", at: "-citations-what-your-corpus-cites-and-what-cites-it" });
  });
});
