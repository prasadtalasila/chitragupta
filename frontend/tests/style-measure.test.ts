import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConfirmStore } from "@/stores/confirm";
import { useShellStore } from "@/stores/shell";

import { OVERVIEW } from "./corpus-data";
import { held } from "./checks-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { ABSENT, EMPTY, FROM, learnt } from "./learnt-style-data";
import { reasonOf } from "./reasons-dom";
import { DRAFT } from "./steps-data";
import { all, button, chips, confirm, find, press, shown, styleAt, words } from "./style-page-dom";

const PAPERS = "&tab=papers";
const ASK = "[data-ask-read]";
const CHOOSE = "[data-choose-papers]";
const GOES = "Wait for the measurement to finish.";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

const rows = (where: string) => all(`${where} tbody tr`).map((row) => [...row.children].map((cell) => words(cell)));

describe("Measure", () => {
  it("measures the choices after the confirmation", async () => {
    const { bodies, plan } = await styleAt(observer, { learnt: ABSENT, measured: learnt({ edited: ["avg-sentence-words: kept your low 10 and high 20; this run measured 18.2 to 24.6."] }) }, PAPERS);
    await press(CHOOSE);
    await press('[data-pick="collection:twins"]');
    await press(`[data-pick="paper:${OVERVIEW}"]`);
    await press("[data-measure]");
    expect(find("[data-paper-picker]")).toBeNull();
    plan.learnt = learnt();
    await confirm();
    expect(bodies(FROM)[0]).toMatchObject({ draft: DRAFT, from_spec: ['collection "Digital Twins"', OVERVIEW] });
    expect(rows("[data-measured]")).toHaveLength(5);
    expect(words(find("[data-measure-notes]"))).toContain("kept your low 10 and high 20");
    expect(useShellStore().said).toBe("Done: Measure");
    expect(document.activeElement).toBe(find(CHOOSE));
    expectFolded();
  });

  it("shows that it runs, also to a person who comes back, and holds the other buttons meanwhile", async () => {
    const { fetcher, router } = await styleAt(observer, {}, PAPERS, DRAFT);
    await press(CHOOSE);
    const release = held(fetcher as never, FROM);
    await press("[data-measure]");
    await confirm();
    void useConfirmStore().open("/api/another", {}, { action: "Go" });
    await shown();
    const going = () => [words(find("[data-measuring]")), reasonOf(find(CHOOSE)), reasonOf(find(ASK)), (find(ASK) as HTMLButtonElement).disabled];
    expect(going()).toEqual(["Measuring the papers. You can leave this page.", GOES, GOES, true]);
    await press(CHOOSE);
    expect(find("[data-paper-picker]")).toBeNull();
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    await router.push("/drafts/dt-overview/survey?step=style&tab=papers");
    await shown();
    expect(going()[0]).toBe("Measuring the papers. You can leave this page.");
    release();
    await shown();
    expect([find("[data-measuring]"), reasonOf(find(CHOOSE))]).toEqual([null, null]);
  });

  it("reads the draft's steps again when it ends after the person has left", async () => {
    const { fetcher, router, asked } = await styleAt(observer, {}, PAPERS);
    await press(CHOOSE);
    const release = held(fetcher as never, FROM);
    await press("[data-measure]");
    await confirm();
    await router.push("/drafts/dt-overview/survey?step=tokens");
    await shown();
    const before = asked("steps=true").length;
    release();
    await shown();
    expect(asked("steps=true")).toHaveLength(before + 1);
  });

  it("leaves the focus where the person took it meanwhile", async () => {
    const { fetcher } = await styleAt(observer, {}, PAPERS);
    await press(CHOOSE);
    const release = held(fetcher as never, FROM);
    await press("[data-measure]");
    await confirm();
    const taken = find(`[data-note="${OVERVIEW}"] button`);
    taken.focus();
    release();
    await shown();
    expect(document.activeElement).toBe(taken);
  });

  it("goes back to the choices when the confirmation is cancelled", async () => {
    const { bodies } = await styleAt(observer, { learnt: ABSENT }, PAPERS);
    await press(CHOOSE);
    await press('[data-pick="collection:twins"]');
    await press("[data-measure]");
    await vi.waitFor(() => expect(find("[data-confirm-cancel]")).not.toBeNull());
    await press("[data-confirm-cancel]");
    expect(all("[data-chip]")).toHaveLength(1);
    expect(bodies(FROM)).toEqual([]);
    await press(button("Cancel"));
    expect(find("[data-paper-picker]")).toBeNull();
    await press(CHOOSE);
    expect(all("[data-chip]")).toEqual([]);
  });

  it("says why it was refused, and keeps the choices for the next try", async () => {
    await styleAt(observer, { learnt: learnt(EMPTY), refused: { [FROM]: { status: 422, reason: "refused", message: "vale is not on PATH." } } }, PAPERS);
    await press(CHOOSE);
    await press('[data-pick="collection:twins"]');
    await press("[data-measure]");
    await confirm();
    expect(words(find("[data-write-like] [role=alert]"))).toBe("vale is not on PATH.");
    await press(CHOOSE);
    expect(chips()).toEqual(["Digital Twins · 3 papers"]);
  });
});
