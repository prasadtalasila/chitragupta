import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useShellStore } from "@/stores/shell";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, button, confirm, ENVELOPE, find, pageAt, PASSES, press, refused, type Reply, shown, unfold, words, wrote } from "./pages-dom";
import { CONFIRMED, DRAFT } from "./steps-data";

interface Job {
  job: string;
  said: string;
  found: boolean;
  more: boolean;
  lines: string[];
  blocked: string | null;
}

const READ = "/api/draft/dossier/upkeep?";
const RENAMES = "/api/draft/dossier/apply-renames";
const PRUNE = "/api/draft/dossier/prune/apply";
const ADD = "/api/draft/dossier/acronyms-suggest/apply";

const quiet = (job: string, said: string): Job => ({ job, said, found: false, more: false, lines: [], blocked: null });
const QUIET: Job[] = [
  quiet("corpus", "The corpus has not changed since the dossier recorded it."),
  quiet("renames", "No recorded rename applies to this draft."),
  quiet("unused", "Nothing to prune."),
  quiet("wording", "No claim reads like its quote."),
  quiet("acronyms", "No new acronym to suggest."),
];
const busy = (): Job[] => QUIET.map((each) => ({ ...each, said: `Something for ${each.job}.`, found: true, more: true }));

let observer: ReturnType<typeof stubResizeObserver>;
let jobs: Job[];

beforeEach(() => {
  observer = stubLanding();
  jobs = QUIET;
});

afterEach(() => {
  buffers.clear();
  unmountAll();
});

function replies(more: Record<string, Reply> = {}): Record<string, Reply> {
  return {
    ...more,
    [READ]: (path) => {
      const job = new URLSearchParams(path.split("?")[1]).get("job");
      const found = job ? jobs.filter((each) => each.job === job).map((each) => ({ ...each, lines: each.more ? [`${job} line`] : [] })) : jobs;
      return answer({ ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs: found });
    },
    "/api/confirm": () => answer({ ...CONFIRMED, title: "Apply the renames?" }),
    ...more,
  };
}

const row = (id: string) => find(`[data-job="${id}"]`);
const at = (query: Record<string, Reply> = {}) => pageAt(observer, "step=upkeep", replies(query));

describe("Upkeep", () => {
  it("lists the five upkeep jobs with what each does, and runs one in place", async () => {
    const { asked } = await at();
    expect(all("[data-job]").map((each) => words(each.querySelector("h2")))).toEqual(["Corpus changes", "Renamed citekeys", "Unused evidence", "Evidence wording", "Acronyms"]);
    expect(all("[data-job]").map((each) => words(each.querySelector("[data-job-does]")))).toEqual([
      "Finds papers the draft relies on that are no longer in the corpus, and new papers its own searches would find.",
      "Swaps citekeys that a sync recorded as renamed, in the draft and its dossier.",
      "Removes notes in evidence.md on papers the draft does not cite.",
      "Warns when a claim in evidence.md reads like its own quote.",
      "Suggests acronyms the draft or its glossary defines and your vocabulary lacks.",
    ]);
    expect(all("[data-job]").map((each) => words(each.querySelector("[data-job-said]")))).toEqual(QUIET.map((each) => each.said));
    expect(asked(READ)).toHaveLength(1);
    jobs = busy();
    await press(button("Check", row("wording")));
    expect(asked(READ).at(-1)).toContain("job=wording");
    expect(words(row("wording").querySelector("[data-job-said]"))).toBe("Something for wording.");
    expect(all('[data-job="wording"] [data-job-line]').map(words)).toEqual(["wording line"]);
    expect(words(row("corpus").querySelector("[data-job-said]"))).toBe(QUIET[0]!.said);
  });

  it("offers no write while there is nothing to do, and says so beside it", async () => {
    await at();
    for (const [id, name] of [["renames", "Apply…"], ["unused", "Prune…"]] as const) {
      const press = button(name, row(id));
      expect(press.disabled).toBe(true);
      expect(document.getElementById(press.getAttribute("aria-describedby")!)!.dataset.jobSaid).toBeDefined();
    }
    expect(button("Add them…", row("acronyms"))).toBeUndefined();
  });

  it("shows what a job found though it has nothing to write", async () => {
    jobs = QUIET.map((each) => (each.job === "unused" ? { ...each, said: "Nothing to prune, but one is left.", more: true } : each));
    await at();
    expect(button("Prune…", row("unused")).disabled).toBe(true);
    expect(button("Show", row("renames"))).toBeUndefined();
    await press(button("Show", row("unused")));
    expect(words(row("unused").querySelector("[data-job-line]"))).toBe("unused line");
    expect(button("Show", row("unused"))).toBeUndefined();
  });

  it("asks before an upkeep job writes", async () => {
    jobs = busy();
    const { bodies, asked } = await at({
      [RENAMES]: () => {
        jobs = QUIET;
        return wrote({ verb: "draft dossier apply-renames", applied: [], refused: {}, dropped: [], draft: DRAFT, said: "Renamed 1 citekey in the draft and its dossier." }, PASSES);
      },
    });
    await press(button("Check", row("corpus")));
    await press(button("Show", row("renames")));
    expect(words(row("renames").querySelector("[data-job-line]"))).toBe("renames line");
    await press(button("Apply…", row("renames")));
    expect(words(find("[data-confirm-write] h2"))).toBe("Apply the renames?");
    expect(bodies(RENAMES)).toEqual([]);
    const steps = asked("steps=true").length;
    await confirm();
    expect(bodies(RENAMES)).toEqual([{ draft: DRAFT, expect: CONFIRMED.expect }]);
    expect(words(row("renames").querySelector("[data-job-done]"))).toBe("Renamed 1 citekey in the draft and its dossier.");
    expect(words(row("renames").querySelector("[data-job-said]"))).toBe(QUIET[1]!.said);
    expect(all("[data-job-line]")).toEqual([]);
    expect(document.activeElement).toBe(row("renames"));
    expect(asked("steps=true").length).toBeGreaterThan(steps);
    expect(useShellStore().said).toBe("Done: Apply the renames");
  });

  it("leaves the keyboard where the person moved it while the write ran", async () => {
    jobs = busy();
    let free: (value: unknown) => void = () => undefined;
    await at({ [PRUNE]: () => new Promise((settle) => (free = settle)) });
    await press(button("Prune…", row("unused")));
    await confirm();
    const more = find("[data-upkeep-more] summary");
    more.tabIndex = 0;
    more.focus();
    free(await wrote({ verb: "draft dossier prune", draft: DRAFT, apply: true, results: {}, said: "Removed." }));
    await shown();
    expect(words(row("unused").querySelector("[data-job-done]"))).toBe("Removed.");
    expect(document.activeElement).toBe(more);
  });

  it("writes nothing when the person cancels", async () => {
    jobs = busy();
    const { bodies } = await at();
    await press(button("Prune…", row("unused")));
    await press("[data-confirm-cancel]");
    expect(bodies(PRUNE)).toEqual([]);
    expect(row("unused").querySelector("[data-job-done]")).toBeNull();
  });

  it("says why a write was refused, in its own row", async () => {
    jobs = busy();
    await at({ [PRUNE]: () => refused("The agent is still working on this draft.", 409, "conflict") });
    await press(button("Prune…", row("unused")));
    await confirm();
    expect(words(row("unused").querySelector("[role=alert]"))).toBe("The agent is still working on this draft.");
    await press(button("Check", row("corpus")));
    expect(words(row("unused").querySelector("[role=alert]"))).toBe("The agent is still working on this draft.");
  });

  it("does not swap citekeys under unsaved text, and says to save first", async () => {
    jobs = busy();
    buffers.set(bufferKey(DRAFT, "sections.md"), { text: "mine", expect: "e" });
    await at();
    const apply = button("Apply…", row("renames"));
    expect(apply.disabled).toBe(true);
    expect(words(document.getElementById(apply.getAttribute("aria-describedby")!))).toBe("Save first: the editor has unsaved changes.");
    expect(button("Prune…", row("unused")).disabled).toBe(false);
  });

  it("offers to add the acronyms it found, once it has listed them", async () => {
    jobs = busy();
    const { bodies } = await at({ [ADD]: () => wrote({ verb: "draft dossier acronyms-suggest", apply: true, path: "p", acronyms: {}, refused: null, said: "Added 2 acronyms to your acronyms file." }) });
    expect(button("Add them…", row("acronyms"))).toBeUndefined();
    await press(button("Check", row("acronyms")));
    await press(button("Add them…", row("acronyms")));
    await confirm();
    expect(bodies(ADD)).toHaveLength(1);
    expect(words(row("acronyms").querySelector("[data-job-done]"))).toBe("Added 2 acronyms to your acronyms file.");
  });

  it("says why the acronyms cannot be added on this machine", async () => {
    jobs = busy().map((each) => ({ ...each, blocked: each.job === "acronyms" ? "You have no acronyms file." : null }));
    await at();
    await press(button("Check", row("acronyms")));
    const add = button("Add them…", row("acronyms"));
    expect(add.disabled).toBe(true);
    expect(words(document.getElementById(add.getAttribute("aria-describedby")!))).toBe("You have no acronyms file.");
  });

  it("says why the jobs or one of them could not be read, and reads them again", async () => {
    let fails = true;
    await at({ [READ]: () => (fails ? refused("No dossier here.", 404, "not_found") : answer({ ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs: QUIET })) });
    expect(words(find("[data-upkeep-problem]"))).toBe("No dossier here.");
    expect(all("[data-job]")).toEqual([]);
    fails = false;
    await press(button("Try again"));
    expect(all("[data-job]")).toHaveLength(5);
    fails = true;
    await press(button("Check", row("corpus")));
    expect(words(row("corpus").querySelector("[role=alert]"))).toBe("No dossier here.");
  });

  it("says a search is running and starts no second job meanwhile", async () => {
    let free: (value: unknown) => void = () => undefined;
    const payload = { ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs: [QUIET[0]] };
    await at({ [`${READ}draft=${encodeURIComponent(DRAFT)}&job=corpus`]: () => new Promise((settle) => (free = settle)) });
    await press(button("Check", row("corpus")));
    expect(words(row("corpus").querySelector("button"))).toBe("Checking…");
    const other = button("Check", row("wording"));
    expect(other.disabled).toBe(true);
    expect(words(document.getElementById(other.getAttribute("aria-describedby")!))).toBe("Wait for the running action to finish.");
    await press(row("corpus").querySelector("button")!);
    free(await answer(payload));
    await shown();
    expect(button("Check", row("wording")).disabled).toBe(false);
  });

  it("keeps every option the old forms had under More", async () => {
    await at();
    expect(find("[data-run]")).toBeNull();
    await unfold("[data-upkeep-more]");
    expect(all("[data-upkeep-more] [data-run]").map(words)).toEqual(["Full status…", "Evidence wording, with scores…", "Suggested acronyms", "Prune chosen citekeys…"]);
  });

  it("reads the jobs again after one of the forms under More wrote", async () => {
    jobs = busy();
    const { asked } = await at({ [PRUNE]: () => wrote({ verb: "draft dossier prune", draft: DRAFT, apply: true, results: {}, said: "Nothing to prune." }) });
    await unfold("[data-upkeep-more]");
    await press(all("[data-upkeep-more] [data-run]").at(-1)!);
    find<HTMLFormElement>("[data-upkeep-more] form").requestSubmit();
    await shown();
    const read = asked(READ).length;
    await confirm();
    expect(asked(READ).length).toBe(read + 1);
  });

  it("starts no write while a job runs", async () => {
    jobs = busy();
    const waiting: ((value: unknown) => void)[] = [];
    const { bodies } = await at({ [READ]: () => new Promise((settle) => waiting.push(settle)) });
    const payload = { ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs };
    waiting.shift()!(await answer(payload));
    await shown();
    await press(button("Show", row("renames")));
    await press(button("Apply…", row("renames")));
    expect(find("[data-confirm-write]")).toBeNull();
    expect(bodies(RENAMES)).toEqual([]);
    waiting.shift()!(await answer({ ...payload, jobs: [jobs[1]] }));
    await shown();
    expect(row("renames").querySelector("[data-job-line]")).toBeNull();
  });

  it.each(["an answer", "a refusal"])("drops %s for a page that was left", async (what) => {
    const waiting: ((value: unknown) => void)[] = [];
    const stays = await at({ [READ]: () => new Promise((settle) => waiting.push(settle)) });
    await stays.router.replace("/drafts/dt-overview/survey?step=tokens");
    waiting.shift()!(await (what === "a refusal" ? refused("late") : answer({ ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs: QUIET })));
    await shown();
    expect(find("[data-upkeep]")).toBeNull();
    expect(find("[role=alert]")).toBeNull();
  });
});
