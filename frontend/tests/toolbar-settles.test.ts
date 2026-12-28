import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { useRovingBar } from "@/composables/useRovingBar";
import { READING } from "@/carry/useCarry";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { disk, REPLIES, reset } from "./held-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, find, pageAt, type Reply, shown, words } from "./pages-dom";
import { stepsAnswer, stepsEntry } from "./steps-data";

const STEPS = "/api/draft/dossier/status?draft";
const TEXT = "/api/draft/text?";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

const names = () => all("[data-tool-id]").map((found) => found.dataset.toolId);
const BAR = '[role="toolbar"][aria-label="Draft"]';
const hiddenOf = (selector: string) => new Set(all(`${BAR} ${selector}`).map((found) => found.closest(".invisible") !== null));
const hidden = () => hiddenOf("[data-tool]:not([data-mode])");
const views = () => hiddenOf("[data-tool][data-mode]");

function held() {
  let done!: (found: unknown) => void;
  const waits = new Promise((resolve) => (done = resolve));
  return { reply: (() => waits) as Reply, answers: done };
}

async function page(replies: Record<string, Reply>, session: object | null = SESSION) {
  const mounted = await pageAt(observer, "step=content", { ...REPLIES, ...replies });
  if (session) useAgentStore().$patch({ session: { ...session } as never });
  await shown();
  return mounted;
}

describe("the draft's toolbar while its page loads", () => {
  it("shows the views at once, and the other tools when the steps say which there are, so none moves from under a press", async () => {
    const steps = held();
    await page({ [STEPS]: steps.reply });
    expect([names()[0], hidden(), views()]).toEqual(["hand", new Set([true]), new Set([false])]);
    steps.answers(await answer(stepsAnswer(stepsEntry({ stage: "draft" }))));
    await shown();
    expect([names().slice(0, 2), hidden()]).toEqual([["revise", "hand"], new Set([false])]);
  });

  it("shows itself without the steps when those cannot be read, and stays when they are asked for again", async () => {
    let again: ReturnType<typeof held> | null = null;
    await page({ [STEPS]: (path, body) => again?.reply(path, body) ?? answer({ detail: "boom" }, 500) });
    expect(hidden()).toEqual(new Set([false]));
    again = held();
    useAgentStore().$patch({ items: [{ kind: "rollback", key: 1, agent: null, rollback: { draft: "content/drafts/dt-overview/survey.md", restored_from: "a", saved_as: "b", restored: [], left: [] } }] as never });
    await shown();
    expect(hidden()).toEqual(new Set([false]));
  });

  it("waits for the text, which can put the strip of an unwritten draft above it, the view switch too", async () => {
    const text = held();
    await page({ [TEXT]: text.reply });
    expect([hidden(), views(), find("[data-prep-strip]")]).toEqual([new Set([true]), new Set([true]), null]);
    text.answers(await answer({ draft: "content/drafts/dt-overview/survey.md", text: "# Twins\n", expect: "e".repeat(64) }));
    await shown();
    expect([hidden(), views(), find("[data-prep-strip]") === null]).toEqual([new Set([false]), new Set([false]), false]);
  });

  it("shows the views once the steps are in where the text cannot be read", async () => {
    const steps = held();
    await page({ [TEXT]: () => answer({ detail: "boom" }, 500), [STEPS]: steps.reply });
    expect(views()).toEqual(new Set([true]));
    steps.answers(await answer(stepsAnswer(stepsEntry({ stage: "draft" }))));
    await shown();
    expect(views()).toEqual(new Set([false]));
  });

  it("keeps the views back while an agent holds the draft and this tab's session has not said it is its own", async () => {
    disk.elsewhere = true;
    await page({}, null);
    expect(views()).toEqual(new Set([true]));
    useAgentStore().$patch({ session: { ...SESSION } });
    await shown();
    expect(views()).toEqual(new Set([false]));
  });

  it("stays shown on each return to a step, while the text is read again", async () => {
    const again = held();
    let reads: Reply = REPLIES[TEXT]!;
    const { router } = await page({ [TEXT]: (path, body) => reads(path, body) });
    expect([names().includes("carry"), hidden()]).toEqual([true, new Set([false])]);
    const before = names();
    await router.replace({ path: router.currentRoute.value.path, query: { step: "scope" } });
    await shown();
    reads = again.reply;
    await router.replace({ path: router.currentRoute.value.path, query: { step: "content" } });
    await shown();
    expect(words(find("[data-read-side]"))).toBe("Loading the text…");
    expect([names(), hidden(), views()]).toEqual([before, new Set([false]), new Set([false])]);
    find("[data-carry]").click();
    await shown();
    expect(words(find("[data-carry-note]"))).toBe(READING);
  });

  it.each([true, false])("waits for the document's own read, after which Carry stays in the row or, the read refused, leaves it: %s", async (reads) => {
    const own = held();
    let asked = 0;
    await page({ [TEXT]: (path, body) => (asked++ ? own.reply(path, body) : REPLIES[TEXT]!(path, body)) });
    expect([asked > 1, names().includes("carry"), hidden()]).toEqual([true, true, new Set([true])]);
    own.answers(await (reads ? REPLIES[TEXT]!(TEXT, {}) : answer({ detail: "boom" }, 500)));
    await shown();
    expect([names().includes("carry"), hidden()]).toEqual([reads, new Set([false])]);
  });

  it("waits for the agent's session, which can say the agent writes a draft", async () => {
    await page({}, null);
    expect(hidden()).toEqual(new Set([true]));
    useAgentStore().$patch({ session: { ...SESSION } });
    await shown();
    expect([hidden(), words(find("[data-hand]"))]).toEqual([new Set([false]), "Hand to agent"]);
  });

  it("does not wait for an agent that cannot be had, nor long for one that does not answer", async () => {
    const waits: [() => void, number][] = [];
    const real = globalThis.setTimeout;
    vi.spyOn(globalThis, "setTimeout").mockImplementation(((run: () => void, ms: number) => (ms === 2500 ? void waits.push([run, ms]) : real(run, ms))) as never);
    await page({}, null);
    expect([hidden(), waits.length]).toEqual([new Set([true]), 1]);
    waits[0]![0]();
    await shown();
    expect(hidden()).toEqual(new Set([false]));
    unmountAll();
    await page({}, null);
    expect(hidden()).toEqual(new Set([true]));
    useAgentStore().problem = "The agent is not installed.";
    await shown();
    expect(hidden()).toEqual(new Set([false]));
  });
});

describe("the arrow keys along a bar", () => {
  it("leave out what is hidden", async () => {
    const away = ref(true);
    await mountWithApp({
      setup: () => {
        const bar = ref<HTMLElement | null>(null);
        const { onKeydown } = useRovingBar(bar, "button");
        return () => h("div", { ref: bar, id: "bar", onKeydown }, ["a", "b", "c"].map((name) => h("button", { id: name, style: { visibility: away.value && name !== "c" ? "hidden" : "visible" } }, name)));
      },
    });
    const at = (name: string) => find(`#${name}`);
    expect(at("c").tabIndex).toBe(0);
    at("c").focus();
    at("c").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true, cancelable: true }));
    expect(document.activeElement).toBe(at("c"));
    away.value = false;
    await shown();
    expect(["a", "b", "c"].map((name) => at(name).tabIndex)).toEqual([0, -1, -1]);
  });

  it("start at the first once a bar that was all hidden is shown", async () => {
    const away = ref(true);
    await mountWithApp({
      setup: () => {
        const bar = ref<HTMLElement | null>(null);
        useRovingBar(bar, "button");
        return () => h("div", { ref: bar, style: { visibility: away.value ? "hidden" : "visible" } }, ["a", "b"].map((name) => h("button", { id: name }, name)));
      },
    });
    away.value = false;
    await shown();
    expect(["a", "b"].map((name) => find(`#${name}`).tabIndex)).toEqual([0, -1]);
  });
});
