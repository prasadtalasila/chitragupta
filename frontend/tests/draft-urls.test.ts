import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { draftOf, draftUrl, keyOf } from "@/lib/draftUrls";
import { createAppRouter } from "@/router";
import AppShell from "@/shell/AppShell.vue";

import { FAILING } from "./draft-dom";
import { mountWithApp, unmountAll, stubResizeObserver } from "./helpers";
import { LIST, landingServer } from "./landing-data";
import { landingAt, settle, stubLanding, text } from "./landing-dom";

const ENTRIES = LIST.dossiers as DossierEntry[];

describe("draftUrl", () => {
  it.each([
    [["dt-overview/survey"], "/drafts/dt-overview/survey"],
    [["dt-overview/survey", "dossier"], "/drafts/dt-overview/survey/-/dossier"],
    [["dt-overview/survey", "dossier", "evidence.md"], "/drafts/dt-overview/survey/-/dossier/evidence.md"],
    [["my topic/a draft"], "/drafts/my%20topic/a%20draft"],
    [["a/-/dossier"], "/drafts/a/%2D/dossier"],
  ] as const)("writes %j as %s", (args, url) => {
    expect(draftUrl(...(args as unknown as Parameters<typeof draftUrl>))).toBe(url);
  });
});

describe("keyOf and draftOf", () => {
  it("map a draft's path to its dossier's name and back through the list", () => {
    expect(keyOf(FAILING, ENTRIES)).toBe("dt-overview/survey");
    expect(draftOf("dt-overview/survey", ENTRIES)).toBe(FAILING);
  });

  it("answer null for a path or a key the list does not hold, and for a dossier with no draft", () => {
    expect(keyOf("content/drafts/nope.md", ENTRIES)).toBeNull();
    expect(draftOf("nope", ENTRIES)).toBeNull();
    expect(draftOf("gone", ENTRIES)).toBeNull();
  });
});

describe("the router", () => {
  const KEYS = ["dt-overview/survey", "a/dossier/b", "a/reviews/b", "my topic/a draft", "-/x", "a/-/dossier", "a/-/reviews/b", "thèse/chapitre un"];

  it.each(KEYS)("reads the key %s back from each of its addresses", (key) => {
    const router = createAppRouter();
    const plain = router.resolve(draftUrl(key));
    expect([plain.name, plain.params.key]).toEqual(["drafts", key]);
    const dossier = router.resolve(draftUrl(key, "dossier", "evidence.md"));
    expect([dossier.name, dossier.params.key, dossier.params.file]).toEqual(["dossier", key, "evidence.md"]);
    const bare = router.resolve(draftUrl(key, "dossier"));
    expect([bare.name, bare.params.key, bare.params.file]).toEqual(["dossier", key, undefined]);
  });

  it.each(KEYS)("sends the retired review page of %s to the draft's own", async (key) => {
    const router = createAppRouter();
    const old = (kind: string) => `${draftUrl(key)}/-/reviews${kind}`;
    const landed = async (kind: string) => {
      await router.push(old(kind));
      const { params, query } = router.currentRoute.value;
      return [params.key, query];
    };
    expect(await landed("")).toEqual([key, { step: "checks" }]);
    expect(await landed("/agenda")).toEqual([key, { step: "report" }]);
    expect(await landed("/a%20b?key=k")).toEqual([key, { step: "checks", check: "a b", key: "k" }]);
  });
});

describe("an address on the draft screen", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(unmountAll);

  it("sends an old draft link to its key, keeping the query", async () => {
    const { router } = await landingAt(observer, 1440, {}, `/draft/${FAILING}?step=outline`);
    expect(router.currentRoute.value.fullPath).toBe("/drafts/dt-overview/survey?step=outline");
  });

  it("sends an old link to a document with no dossier home with a notice", async () => {
    const { router } = await landingAt(observer, 1440, {}, "/draft/content/drafts/loose.md");
    expect(router.currentRoute.value.path).toBe("/");
    expect(text()).toContain("loose.md is not a draft: it has no dossier.");
  });

  it("sends an old link home with no notice when the list cannot load", async () => {
    const { router } = await landingAt(observer, 1440, { list: 500 }, `/draft/${FAILING}`);
    expect(router.currentRoute.value.path).toBe("/");
    expect(text()).not.toContain("is not a draft");
  });

  it("keeps the key it moved to when the list answers for the key before", async () => {
    let release!: () => void;
    const held = new Promise<void>((done) => (release = done));
    const fetcher = landingServer();
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/draft/dossier/list")) await held;
      return served(path);
    });
    const { router } = await mountWithApp(AppShell, {}, "/drafts/dt-overview/nope");
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    await router.replace("/drafts/dt-overview/survey");
    release();
    await settle();
    await settle();
    expect(router.currentRoute.value.path).toBe("/drafts/dt-overview/survey");
    expect(text()).not.toContain("is not a draft");
  });

  it("sends a key the list does not hold home with a notice", async () => {
    const { router } = await landingAt(observer, 1440, {}, "/drafts/dt-overview/nope");
    expect(router.currentRoute.value.path).toBe("/");
    expect(text()).toContain("nope is not a draft: it has no dossier.");
  });
});

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const found = path.join(dir, name);
    return statSync(found).isDirectory() ? sources(found) : /\.(ts|vue)$/.test(name) ? [found] : [];
  });
}

describe("the webapp's draft links", () => {
  it("are all written by draftUrl", () => {
    const root = path.resolve(__dirname, "../src");
    const composed = sources(root).filter((file) => !file.endsWith("router.ts") && /["'`]\/draft\//.test(readFileSync(file, "utf8")));
    expect(composed).toEqual([]);
  });
});
