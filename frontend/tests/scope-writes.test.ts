import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConfirmStore } from "@/stores/confirm";
import { useStepsStore } from "@/stores/steps";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CARD_ROWS, cardList } from "./reader-data";
import { change } from "./reader-dom";
import { DRAFT, stepsAnswer, stepsEntry } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;
beforeEach(() => {
  observer = stubLanding();
});
afterEach(() => {
  useConfirmStore().cancel();
  unmountAll();
});

const LISTS = [
  { name: "language", pick: "[data-scope-language-pick]", first: "en-GB", second: "en-US", third: "en-IN" },
  { name: "card", pick: "[data-scope-card-pick]", first: "mine", second: "ece", third: "" },
] as const;

type List = (typeof LISTS)[number];
const list = ({ pick }: List) => document.querySelector<HTMLSelectElement>(pick)!;
const text = () => document.querySelector("[data-read-side]")?.textContent;
const resize = async (width: number) => {
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
};

async function onDisk() {
  const disk: Record<string, string | null> = { language: null, card: null };
  const held: (() => void)[] = [];
  const state = { hold: false, fail: false };
  const mounted = await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ language: null, card: null })), cards: cardList(CARD_ROWS) }, "?step=scope");
  const before = mounted.fetcher.getMockImplementation()!;
  mounted.fetcher.mockImplementation((async (asked: string, init?: RequestInit) => {
    const name = asked.split("set-")[1];
    if (asked.startsWith("/api/draft/dossier/set-")) {
      const sent = (JSON.parse(String(init!.body)) as Record<string, string | null>)[name!]!;
      disk[name!] = sent;
      const standing = (await ((await before(asked)) as Response).json()) as { payload: Record<string, unknown> };
      standing.payload[name!] = sent;
      return answer(standing);
    }
    if (asked.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: `# Scope\n\n- language: ${disk.language}\n- card: ${disk.card}\n`, expect: "f".repeat(64), editable: true });
    if (!asked.includes("steps=true")) return before(asked);
    const read = stepsAnswer(stepsEntry({ ...disk }));
    if (state.hold) await new Promise<void>((done) => held.push(done));
    return state.fail ? answer({}, 500) : answer(read);
  }) as unknown as typeof before);
  const release = async () => {
    held.shift()!();
    await settle();
  };
  return { ...mounted, disk, state, held, release };
}

async function asked(of: List, choice: string): Promise<void> {
  await change(list(of), choice);
  await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
}

async function wrote(of: List, choice: string): Promise<void> {
  await asked(of, choice);
  await useConfirmStore().go();
  await settle();
}

describe.each(LISTS)("the $name list above Scope, after a write", (of) => {
  it.each([[1440, 1000], [1440, 390], [390, 1440]])("shows it, and the text with it, where the page was built again while it was asked: %i to %i px", async (from, to) => {
    await onDisk();
    await resize(from);
    const old = list(of);
    await asked(of, of.second);
    await resize(to);
    expect(list(of)).not.toBe(old);
    await useConfirmStore().go();
    await vi.waitFor(() => expect(text()).toContain(`${of.name}: ${of.second}`));
    await settle();
    expect(list(of).value).toBe(of.second);
  });

  it("keeps the second of two quick writes over a read begun before it", async () => {
    const { state, held, release } = await onDisk();
    state.hold = true;
    await wrote(of, of.first);
    await wrote(of, of.second);
    expect([held.length, list(of).value]).toEqual([1, of.second]);
    await release();
    expect(useStepsStore().drafts[DRAFT]!.entry![of.name]).toBe(of.first);
    expect(list(of).value).toBe(of.second);
    await release();
    expect(list(of).value).toBe(of.second);
  });

  it("keeps the second choice on show while the first is written", async () => {
    await onDisk();
    await asked(of, of.first);
    const first = useConfirmStore().go();
    await change(list(of), of.second);
    await first;
    await flushPromises();
    await settle();
    expect(list(of).value).toBe(of.second);
    useConfirmStore().cancel();
    await settle();
    expect(list(of).value).toBe(of.first);
  });

  it("follows the file again once a read begun after the write lands, though the first one failed", async () => {
    const { disk, state } = await onDisk();
    state.fail = true;
    await wrote(of, of.second);
    expect([useStepsStore().drafts[DRAFT]!.state, list(of).value]).toEqual(["error", of.second]);
    [state.fail, disk[of.name]] = [false, of.third || null];
    await useStepsStore().refresh(DRAFT);
    await settle();
    expect(list(of).value).toBe(of.third);
  });
});

describe("a write above Scope that ends after the person left", () => {
  const [LANGUAGE] = LISTS;

  it.each(["content", "outline", "checks"])("reads the steps again on another step: %s", async (step) => {
    const { router } = await onDisk();
    await asked(LANGUAGE, "en-US");
    await router.replace({ query: { step } });
    await vi.dynamicImportSettled();
    await settle();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useStepsStore().drafts[DRAFT]!.entry!.language).toBe("en-US"));
    expect(document.querySelector(`[data-step="${step}"]`)).not.toBeNull();
  });

  it.each(["/drafts/dt-overview/other?step=scope", "/"])("reads the steps of its own draft, and no other document, from %s", async (path) => {
    const { router, fetcher } = await onDisk();
    await asked(LANGUAGE, "en-US");
    await router.push(path);
    await vi.dynamicImportSettled();
    await settle();
    const files = calls(fetcher, "dossier/file?");
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useStepsStore().drafts[DRAFT]!.entry!.language).toBe("en-US"));
    await settle();
    expect(calls(fetcher, "dossier/file?")).toBe(files);
  });
});
