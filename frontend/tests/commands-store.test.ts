import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import { READ_VIEWS, WRITE_VIEWS, type ReadView } from "@/commands/specs";
import { isWrite, keyOf, layersOf, leafPath, LISTED, nameOf, useCommandsStore, viewAt, viewLink } from "@/stores/commands";

const STYLE: ReadView = { path: "/api/draft/style", leaf: "draft style", fields: { drafts: "drafts" }, only: {}, single: [], optional: [] };
const DRAFT = "content/drafts/a.md";

beforeEach(() => setActivePinia(createPinia()));

describe("the commands store", () => {
  it("names a view's route by its leaf's words", () => {
    expect(leafPath("review verbatim scan")).toBe("review/verbatim/scan");
    expect(viewAt("review/verbatim/scan")?.leaf).toBe("review verbatim scan");
    expect(viewAt("doctor")?.path).toBe("/api/doctor");
    expect(viewAt("review/nothing")).toBeNull();
  });

  it("groups the views by layer in the table's order", () => {
    const layers = layersOf(READ_VIEWS);
    expect(layers.map((layer) => layer.title)).toEqual(["Corpus", "Draft", "Review", "Doctor", "Figure"]);
    expect(layers.flatMap((layer) => layer.views)).toHaveLength(READ_VIEWS.length);
    expect(useCommandsStore().layers).toEqual(layersOf(LISTED));
  });

  it("lists each write that is no button beside a read view, reached by its route", () => {
    const writes = LISTED.filter(isWrite);
    expect(writes).toHaveLength(WRITE_VIEWS.filter((view) => !view.beside).length);
    expect(new Set(LISTED.map(keyOf)).size).toBe(LISTED.length);
    const redline = viewAt("draft/diff/redline")!;
    expect([nameOf(redline), keyOf(redline)]).toEqual(["draft diff: redline", "draft/diff/redline"]);
    expect(nameOf(viewAt("doctor")!)).toBe("doctor");
    expect(useCommandsStore().linkTo(redline)).toEqual({ path: "/commands/draft/diff/redline", query: {} });
  });

  it("links a step's command to its view with the draft filled in, where the view takes one", () => {
    expect(viewLink("review coverage", DRAFT)).toEqual({ path: "/commands/review/coverage", query: { draft: DRAFT } });
    expect(viewLink("draft style", DRAFT, [STYLE])).toEqual({ path: "/commands/draft/style", query: { drafts: DRAFT } });
    expect(viewLink("draft retrieve search", DRAFT)).toEqual({ path: "/commands/draft/retrieve/search", query: {} });
    expect(viewLink("review coverage", null)).toEqual({ path: "/commands/review/coverage", query: {} });
    expect(viewLink("draft dossier stamp", DRAFT)).toBeNull();
  });

  it("remembers each view's query for the list's link", () => {
    const store = useCommandsStore();
    const view = viewAt("doctor")!;
    expect(store.linkTo(view)).toEqual({ path: "/commands/doctor", query: {} });
    store.remember("doctor", { x: "1" });
    expect(store.linkTo(view)).toEqual({ path: "/commands/doctor", query: { x: "1" } });
  });
});
