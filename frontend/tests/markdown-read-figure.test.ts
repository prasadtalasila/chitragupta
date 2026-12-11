import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { h } from "vue";

import * as dossierFile from "@/api/dossierFile";
import MarkdownRead from "@/document/MarkdownRead.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";

beforeEach(() => {
  withToken();
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
});
afterEach(unmountAll);

it("asks its own figure loader for an image, never the draft's figure route", async () => {
  const figure = vi.fn(() => Promise.resolve(new Blob([new Uint8Array([0xff, 0xd8])], { type: "image/jpeg" })));
  const drafts = vi.spyOn(dossierFile, "getFigure");
  await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: "content/drafts/dt-overview/survey.md", text: "![x](figures/a.jpg)", unknown: [], figure }) });
  await vi.waitFor(() => expect(document.querySelector("[data-read] img")?.getAttribute("src")).toMatch(/^data:image\/jpeg;base64,/));
  expect(figure).toHaveBeenCalledWith("figures/a.jpg");
  expect(drafts).not.toHaveBeenCalled();
});
