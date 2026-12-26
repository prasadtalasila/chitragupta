import { describe, expect, it } from "vitest";

import { createAppRouter } from "@/router";

import { dossierFile } from "@/usage/parts";
import { checksOpen, dossierLink, dossierOpen, draftLink, draftOpen, paperLink, reviewLink, topicsLink, usageOf } from "@/usage/links";

const USAGE = "paper=sample_dt_sync_2023&ask=1";

describe("links out of a usage answer", () => {
  it("opens a draft at a line with the paper marked and the question kept", () => {
    expect(draftLink("dt-overview/survey", 22, "sample_dt_sync_2023", USAGE)).toEqual({ path: "/drafts/dt-overview/survey", query: { line: "22", key: "sample_dt_sync_2023", usage: USAGE } });
  });

  it("opens a draft at the paper with no line", () => {
    expect(draftOpen("dt-overview/survey", USAGE, "sample_dt_sync_2023")).toEqual({ path: "/drafts/dt-overview/survey", query: { key: "sample_dt_sync_2023", usage: USAGE } });
    expect(draftOpen("dt-overview/survey", USAGE)).toEqual({ path: "/drafts/dt-overview/survey", query: { usage: USAGE } });
  });

  it("opens a draft's dossier or reviews with the question kept", () => {
    expect(checksOpen("dt-overview/survey", USAGE)).toEqual({ path: "/drafts/dt-overview/survey", query: { step: "checks", usage: USAGE } });
    expect(dossierOpen("dt-overview/survey", USAGE)).toEqual({ path: "/drafts/dt-overview/survey/-/dossier", query: { usage: USAGE } });
  });

  it("opens a dossier file at a line, or at the paper when there is no line", () => {
    expect(dossierLink("dt-overview/survey", "evidence.md", "sample_dt_sync_2023", USAGE, 9)).toEqual({ path: "/drafts/dt-overview/survey/-/dossier/evidence.md", query: { key: "sample_dt_sync_2023", usage: USAGE, line: "9" } });
    const retrieval = dossierLink("dt-overview/survey", "retrieval.md", "sample_std_interop_2021", USAGE) as { query: Record<string, string> };
    expect(retrieval.query).toEqual({ key: "sample_std_interop_2021", usage: USAGE });
    expect("line" in retrieval.query).toBe(false);
  });

  it("opens a review filtered to the paper", () => {
    expect(reviewLink("dt-overview/survey", "support", "sample_dt_sync_2023", USAGE)).toEqual({ path: "/drafts/dt-overview/survey", query: { step: "checks", check: "support", key: "sample_dt_sync_2023", usage: USAGE } });
  });

  it("opens a paper in the reader", () => {
    expect(paperLink("sample_dt_sync_2023")).toEqual({ name: "paper", params: { citekey: "sample_dt_sync_2023" } });
    expect(topicsLink("digital twin")).toEqual({ path: "/corpus/topics/table", query: { sel: "digital twin" } });
    expect(usageOf("sample_dt_sync_2023")).toEqual({ path: "/corpus/usage", query: { paper: "sample_dt_sync_2023", ask: "1" } });
  });
});

describe("a paper's link, for every character a citekey may hold", () => {
  const KEYS = ["KEY#b", "KEY?b", "KEY%23b", "KEY%b", "KEY/b", "KEY_ü"];

  it("names the same citekey once the router reads it back", () => {
    const router = createAppRouter();
    for (const key of KEYS) expect(router.resolve(paperLink(key)).params.citekey).toBe(key);
  });

  it("keeps the citekey whole through the old workspace address", async () => {
    const router = createAppRouter();
    for (const key of KEYS) {
      await router.push(`/workspace/${encodeURIComponent(key)}`);
      expect([router.currentRoute.value.name, router.currentRoute.value.params.citekey]).toEqual(["paper", key]);
    }
  });
});

describe("the dossier files a judgement can link", () => {
  it("knows the three dossier files and no other", () => {
    expect(["evidence.md", "rejected.md", "retrieval.md", "notes.md", ""].map(dossierFile)).toEqual(["evidence.md", "rejected.md", "retrieval.md", null, null]);
  });
});
