import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as drafts from "@/api/drafts";
import { useDraftTitlesStore } from "@/stores/draftTitles";

import { dossierList } from "./commands-data";

vi.mock("@/api/drafts", () => ({ listDrafts: vi.fn() }));

beforeEach(() => {
  setActivePinia(createPinia());
  vi.mocked(drafts.listDrafts).mockReset();
});

describe("the drafts' titles", () => {
  it("names a listed draft by its title, and any other by its file", async () => {
    const listed = dossierList(["one"]);
    vi.mocked(drafts.listDrafts).mockResolvedValue({ ...listed, dossiers: [{ ...listed.dossiers[0]!, title: "Twins at a glance" }] } as never);
    const titles = useDraftTitlesStore();
    await titles.load();
    expect(titles.titleOf("content/drafts/one.md")).toBe("Twins at a glance");
    expect(titles.titleOf("content/drafts/elsewhere/notes.md")).toBe("notes.md");
  });

  it("lists the drafts once, and asks again after a failed list", async () => {
    vi.mocked(drafts.listDrafts).mockRejectedValueOnce(new Error("offline")).mockResolvedValue(dossierList(["one"]) as never);
    const titles = useDraftTitlesStore();
    await titles.load();
    expect(titles.asked).toBe(false);
    await titles.load();
    await titles.load();
    expect(drafts.listDrafts).toHaveBeenCalledTimes(2);
  });

  it("keeps an untitled draft named by its file", () => {
    const titles = useDraftTitlesStore();
    titles.remember(dossierList(["one"]).dossiers as never);
    expect(titles.titleOf("content/drafts/one.md")).toBe("one.md");
  });
});
