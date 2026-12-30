import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import type { AgendaEntry } from "@/api/generated/draft/dossier/status";
import { fileAgenda, getReading } from "@/api/reader";
import AgendaList from "@/steps/AgendaList.vue";

import { agendaOf, PROSE, TERM, WRONG } from "./agenda-reader-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { FINDINGS, KNOWN, reading } from "./reader-data";
import { refused, setUpReader } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, deferred } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const rowOf = (id: string) => document.querySelector<HTMLElement>(`[data-agenda-item="${id}"]`)!;

describe("the agenda and what the reader knows now", () => {
  const report = (settled = {}, gone: string[] = []) => vi.mocked(getReading).mockResolvedValue(reading({ findings: FINDINGS.filter((one) => one.id !== "bbbb"), settled, gone }));
  const mounted = async (props: { agenda: AgendaEntry | null; draft: string }, onAccepted = vi.fn()) => {
    await mountWithApp({ setup: () => () => h(AgendaList, { ...props, onAccepted }) });
    await settle();
    return onAccepted;
  };
  beforeEach(setUpReader);
  afterEach(unmountAll);

  it.each([
    ["a word an earlier chapter marked", () => report({ aaaa: KNOWN }), [WRONG, TERM, PROSE]],
    ["a finding opened again", () => report(), [WRONG, PROSE]],
    ["a sentence that is gone", () => report({}, ["cccc"]), [WRONG, TERM]],
  ])("files the agenda once more for %s, and only once", async (_, given, items) => {
    given();
    const props = reactive({ agenda: agendaOf(items), draft: DRAFT });
    const filed = await mounted(props);
    expect([vi.mocked(fileAgenda).mock.calls, filed.mock.calls.length]).toEqual([[[DRAFT]], 1]);
    props.agenda = { ...props.agenda, filed_at: "later" };
    await settle();
    expect(fileAgenda).toHaveBeenCalledTimes(1);
  });

  it("looks again when the window comes back and a word was marked elsewhere", async () => {
    let answers = "a";
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ draft: DRAFT, folder: "f", reports: [{ kind: "reader", md: null, json: "r.json", modified: null, read: null, answers, stale: false }] }), { headers: { "content-type": "application/json" } })));
    report();
    await mounted({ agenda: agendaOf([WRONG, TERM]), draft: DRAFT });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(fileAgenda).not.toHaveBeenCalled();
    answers = "b";
    report({ aaaa: KNOWN });
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(fileAgenda).toHaveBeenCalledTimes(1));
  });

  it("leaves an agenda alone that lists what is open, that nobody filed, or whose draft nobody read", async () => {
    report();
    await mounted({ agenda: agendaOf([WRONG, TERM, PROSE]), draft: DRAFT });
    await mounted({ agenda: null, draft: DRAFT });
    vi.mocked(getReading).mockResolvedValue(null);
    await mounted({ agenda: agendaOf([PROSE]), draft: DRAFT });
    vi.mocked(getReading).mockRejectedValue(refused("The report cannot be read."));
    await mounted({ agenda: agendaOf([PROSE]), draft: DRAFT });
    expect(fileAgenda).not.toHaveBeenCalled();
  });

  it("keeps the list as it was filed when the agenda cannot be filed, and Dismiss works after it", async () => {
    report();
    vi.mocked(fileAgenda).mockRejectedValue(refused("The folder cannot be written."));
    const filed = await mounted({ agenda: agendaOf([TERM]), draft: DRAFT });
    expect(filed).not.toHaveBeenCalled();
    expect(button(rowOf("aaaa"), "Dismiss").getAttribute("aria-disabled")).toBeNull();
  });

  it("files again at the next look after a refusal, and stops asking when it stays refused", async () => {
    const look = async () => {
      window.dispatchEvent(new Event("focus"));
      await settle();
    };
    report();
    vi.mocked(fileAgenda).mockRejectedValueOnce(refused("Another command is filing."));
    const filed = await mounted({ agenda: agendaOf([TERM]), draft: DRAFT });
    expect([vi.mocked(fileAgenda).mock.calls.length, filed.mock.calls.length]).toEqual([1, 0]);
    await look();
    await look();
    expect([vi.mocked(fileAgenda).mock.calls.length, filed.mock.calls.length]).toEqual([2, 1]);
    unmountAll();
    vi.mocked(fileAgenda).mockClear().mockRejectedValue(refused("The folder cannot be written."));
    await mounted({ agenda: agendaOf([TERM]), draft: DRAFT });
    for (let looks = 0; looks < 6; looks += 1) await look();
    expect(fileAgenda).toHaveBeenCalledTimes(3);
  });

  it("says nothing to a page that has left the agenda meanwhile", async () => {
    report();
    const { promise, done } = deferred();
    vi.mocked(fileAgenda).mockImplementation(() => promise.then(() => undefined));
    const filed = await mounted({ agenda: agendaOf([TERM]), draft: DRAFT });
    expect(fileAgenda).toHaveBeenCalled();
    unmountAll();
    done();
    await settle();
    expect(filed).not.toHaveBeenCalled();
  });
});
