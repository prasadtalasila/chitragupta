import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import AgendaView from "@/workspace/AgendaView.vue";
import { stepOf } from "@/workspace/catalogue";

import { withToken } from "./agent-server";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { all, find, shown, words } from "./pages-dom";
import { DRAFT, FILED, stepsEntry, stepsServer } from "./steps-data";

const RERUN = '[data-run="POST /api/review/agenda"]';

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

async function report(first: StepsEntry | null) {
  const entry = ref(first);
  const fetcher = stepsServer();
  const answered = fetcher.getMockImplementation()!;
  const filed = { ...FILED, written: { md: "content/review/dt-overview/survey.agenda.md", json: "content/review/dt-overview/survey.agenda.json" } };
  fetcher.mockImplementation(((path: string) => (path === "/api/review/agenda" ? Promise.resolve(new Response(JSON.stringify(filed), { status: 200, headers: { "content-type": "application/json" } })) : answered(path))) as never);
  await mountWithApp({ setup: () => () => h(AgendaView, { step: stepOf("report")!, draft: DRAFT, entry: entry.value, onChanged: () => (entry.value = stepsEntry()) }) });
  await shown();
  return entry;
}

const names = () => all("[data-run]").length;

describe("the Report step's commands", () => {
  it("stay the same buttons when the steps bring a filed agenda, and Recheck with it", async () => {
    const entry = await report(null);
    const before = find(RERUN);
    expect(names()).toBe(2);
    entry.value = stepsEntry();
    await shown();
    expect([names(), find(RERUN) === before]).toEqual([3, true]);
  });

  it("keep the first run's result when Recheck joins them", async () => {
    await report(stepsEntry({ agenda: null }));
    expect(names()).toBe(2);
    find(RERUN).click();
    await vi.waitFor(() => expect(names()).toBe(3));
    await shown();
    expect(words(find('[aria-label="Files written"]'))).toContain("survey.agenda.md");
  });
});
