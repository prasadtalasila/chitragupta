import { describe, expect, it, vi } from "vitest";
import { h, nextTick, ref } from "vue";

import OutlineSplit from "@/outline/OutlineSplit.vue";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { answer, hitOf, OVERVIEW, searchAnswer } from "./corpus-data";
import { mountWithApp } from "./helpers";
import { observer, sections, split } from "./outline-dom";
import { FIRST, NOTES, outlinePayload, outlineServer, sent, SURVEY } from "./outline-data";
import { settle } from "./paper-dom";

function retrieved(): string {
  return document.querySelector("[data-retrieval]")!.textContent!;
}

function alert(): string | undefined {
  return document.querySelector('[data-retrieval] [role="alert"]')?.textContent ?? undefined;
}

function hits(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>("[data-hit]")];
}

async function searched(): Promise<void> {
  await split("retrieval", 1000, `&section=${encodeURIComponent(FIRST)}`);
  await vi.waitFor(() => expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("digital twin definition"));
  (document.querySelector("[data-retrieval-form] button[type=submit]") as HTMLButtonElement).click();
  await vi.waitFor(() => expect(hits()).toHaveLength(3));
}

function submit(): void {
  (document.querySelector("[data-retrieval-form]") as HTMLFormElement).dispatchEvent(new Event("submit"));
}

describe("the paper chooser", () => {
  async function typed(words: string): Promise<void> {
    vi.useFakeTimers();
    const box = document.querySelector<HTMLInputElement>('[aria-label="Find a paper"]')!;
    box.value = words;
    box.dispatchEvent(new Event("input"));
    await vi.advanceTimersByTimeAsync(300);
    vi.useRealTimers();
    await settle();
  }

  function said(): string {
    return document.querySelector("[data-paper-chooser]")!.textContent!.replace(/\s+/g, " ");
  }

  it("says what it is for, searching, no match, no ledger and a refusal, and clears on an empty box", async () => {
    let next: () => Promise<unknown> = () => answer({ verb: "corpus ledger", command: "c", version: "1", notes: [], view: "items", status: null, collection: null, find: "x", field: "all", author: null, sort: "match", desc: false, rows: [] });
    outlineServer({ ledger: () => next() });
    await split();
    expect(said()).toContain("Find a paper to read its passages beside the outline.");
    const box = document.querySelector<HTMLInputElement>('[aria-label="Find a paper"]')!;
    box.value = "zz";
    box.dispatchEvent(new Event("input"));
    await nextTick();
    expect(said()).toContain("Searching…");
    await typed("zzz");
    expect(said()).toContain("No paper matches.");
    next = () => answer({ verb: "corpus ledger", command: "c", version: "1", notes: [], view: "no_ledger", message: "No ledger yet." });
    await typed("twins");
    expect(said()).toContain("No ledger yet.");
    next = () => answer({ detail: "boom" }, 500);
    await typed("twin");
    expect(said()).toContain("could not load (500: boom)");
    expect(useConsoleStore().last).toMatchObject({ title: "corpus ledger", failed: true });
    next = () => Promise.reject(new TypeError("network"));
    await typed("twi");
    expect(said()).toContain("The server is not answering.");
    await typed("  ");
    expect(said()).toContain("Find a paper to read its passages beside the outline.");
  });
});

describe("Pick from Prepare › Retrieval", () => {
  it("runs the cursor section's query and lists its passages best first", async () => {
    outlineServer();
    await searched();
    expect([...document.querySelectorAll("#retrieval-queries option")].map((found) => found.getAttribute("value"))).toEqual(["digital twin definition", "twin taxonomy"]);
    expect(document.querySelector("#retrieval-title")!.textContent).toBe(`Retrieved for ${FIRST} · 3 passages`);
    expect(useConsoleStore().last!.command).toBe("draft retrieve search");
    expect(hits().map((found) => found.dataset.citekey)).toEqual([OVERVIEW, "sample_dt_sync_2023", "sample_dt_factory_2022"]);
    expect(hits()[2]!.querySelector("[data-pick]")).toBeNull();
  });

  it("opens a hit that names no passage as its paper, to pick there, and goes back to the passages", async () => {
    outlineServer();
    await searched();
    hits()[2]!.querySelector<HTMLButtonElement>("[data-read-hit]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    await vi.waitFor(() => expect(document.querySelectorAll("article[data-passage]")).toHaveLength(3));
    expect(document.querySelector("[data-retrieval]")).toBeNull();
    document.querySelector<HTMLButtonElement>("[data-back-to-hits]")!.click();
    await settle();
    expect(hits()).toHaveLength(3);
  });

  it("picks a passage under the cursor, says a paper that would not load, and shows a paper's evidence", async () => {
    const fetcher = outlineServer();
    await searched();
    hits()[0]!.querySelector<HTMLButtonElement>("[data-pick]")!.click();
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1));
    expect(sent(fetcher, "/api/draft/dossier/pick")[0]).toMatchObject({ heading: FIRST, citekey: OVERVIEW, passage: 1 });
    await vi.waitFor(() => expect(hits()[0]!.querySelector("[data-picked]")?.textContent).toBe(`✓ Picked into §2 ${FIRST}`));
    hits()[1]!.querySelector<HTMLButtonElement>("[data-pick]")!.click();
    await vi.waitFor(() => expect(useShellStore().toast?.text).toContain("is not in the corpus"));
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(hits()[0]!.querySelector("[data-evidence-list]")?.textContent).toContain("Two windows."));
    expect(useConsoleStore().last!.command).toBe("chitragupta draft retrieve evidence");
  });

  it("asks for a section, runs a query typed once however often it is sent, and says a refusal and an empty answer", async () => {
    let search: () => Promise<unknown> = () => answer({ detail: "boom" }, 500);
    const fetcher = outlineServer({ search: () => search() });
    await split("retrieval");
    await vi.waitFor(() => expect(retrieved()).toContain("Choose a section in the outline to search its queries."));
    expect(document.querySelector("#retrieval-title")!.textContent).toBe("Retrieval");
    submit();
    await settle();
    expect(useConsoleStore().entries).toHaveLength(0);
    const box = document.querySelector<HTMLInputElement>("#retrieval-query")!;
    box.value = "asset models";
    box.dispatchEvent(new Event("input"));
    submit();
    submit();
    await vi.waitFor(() => expect(alert()).toContain("could not load (500: boom)"));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/retrieve/search"))).toHaveLength(1);
    search = () => Promise.reject(new TypeError("network"));
    submit();
    await vi.waitFor(() => expect(alert()).toBe("The server is not answering."));
    search = () => answer(searchAnswer("x", []));
    submit();
    await vi.waitFor(() => expect(retrieved()).toContain("No passage matches."));
  });

  it("picks a passage the paper no longer holds by its index, and says why its evidence would not load", async () => {
    let evidence: () => Promise<unknown> = () => answer({ detail: "no" }, 500);
    const fetcher = outlineServer({ search: () => answer(searchAnswer("x", [{ ...hitOf(OVERVIEW, "Only."), passage_index: 9 }])), evidence: () => evidence() });
    const { router } = await split("retrieval");
    const box = document.querySelector<HTMLInputElement>("#retrieval-query")!;
    box.value = "asset models";
    box.dispatchEvent(new Event("input"));
    submit();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-hit]")).toHaveLength(1));
    document.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(alert()).toContain("could not load (500: no)"));
    evidence = () => Promise.reject(new TypeError("network"));
    document.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(alert()).toBe("The server is not answering."));
    expect(document.querySelector("[data-hit] [data-pick]")!.getAttribute("aria-disabled")).toBe("true");
    await router.replace({ query: { ...router.currentRoute.value.query, section: FIRST } });
    await settle();
    document.querySelector<HTMLButtonElement>("[data-hit] [data-pick]")!.click();
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")[0]).toMatchObject({ citekey: OVERVIEW, passage: 9 }));
  });
});

describe("another draft", () => {
  it("drops a late answer for the draft before, empties the paper and shows the new draft's sections", async () => {
    const waiting: ((value: unknown) => void)[] = [];
    let late = true;
    outlineServer({
      outline: () => (late ? new Promise((done) => waiting.push(done)) : answer(outlinePayload({ sections: [outlinePayload().sections[0]] }))),
    });
    const draft = ref(SURVEY);
    await mountWithApp({ setup: () => () => h(OutlineSplit, { draft: draft.value, left: "paper" }) }, {}, `/draft/${SURVEY}?step=outline`);
    useLayoutStore().setWidth(1440);
    observer.resize(document.querySelector("[data-split]")!, 1000);
    await settle();
    draft.value = NOTES;
    await settle();
    waiting[0]!(await answer(outlinePayload()));
    await settle();
    draft.value = SURVEY;
    await settle();
    waiting[1]!(await answer({ detail: "boom" }, 500));
    await settle();
    late = false;
    expect(document.querySelector("[data-outline]")!.textContent).toContain("Loading the outline…");
    draft.value = NOTES;
    await vi.waitFor(() => expect(sections()).toHaveLength(1));
    expect(document.querySelector("[data-paper-chooser]")).not.toBeNull();
  });
});

describe("the split", () => {
  it("becomes Paper | Outline tabs where two halves do not fit, and gives the outline its own Side by side", async () => {
    outlineServer();
    await split("paper", 700);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    expect(document.querySelector("[data-split]")!.getAttribute("data-tabbed")).toBe("true");
    const tabs = [...document.querySelectorAll<HTMLElement>('[role="tablist"] [role="tab"]')];
    expect(tabs.map((found) => found.textContent)).toEqual(["Paper", "Outline"]);
    expect(document.querySelector('[role="tablist"]')!.getAttribute("aria-label")).toBe("Paper | Outline");
    expect((document.querySelector("[data-split-second]") as HTMLElement).style.display).toBe("none");
    tabs[1]!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect((document.querySelector("[data-split-first]") as HTMLElement).style.display).toBe("none");
    expect(document.querySelector('[data-outline-view="split"]')!.getAttribute("aria-disabled")).toBeNull();
    document.querySelector<HTMLButtonElement>('[data-outline-view="split"]')!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector('[data-outline] [data-document]')!.getAttribute("data-mode")).toBe("split");
  });

  it("names Passages | Outline for Retrieval, and is tabs on the medium tier", async () => {
    outlineServer();
    await split("retrieval", 1000);
    useLayoutStore().setWidth(1000);
    await settle();
    expect(document.querySelector('[role="tablist"]')!.getAttribute("aria-label")).toBe("Passages | Outline");
  });
});
