import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import NextLine from "@/components/NextLine.vue";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";
import { NEXT, type NextRule } from "@/workspace/next";
import StepMenu from "@/workspace/StepMenu.vue";
import SaveFirstDialog from "@/workspace/SaveFirstDialog.vue";

import { SESSION } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { stepButton, stepsAt } from "./steps-dom";
import { DRAFT, KEY, stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";

const TEXT = `# Twins\n\nOne.\n\nTwo [@${KEY}].\n`;
let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  withToken();
});
afterEach(() => {
  unmountAll();
  buffers.clear();
});

const said = (rule: NextRule) => ({ rule, said: `the ${rule} sentence.`, evidence: "" });
const entryOf = (rule: NextRule, fields: Partial<StepsEntry> = {}) => stepsEntry({ next: said(rule), ...fields });

async function at(rule: NextRule | null, query = "", fields: Partial<StepsEntry> = {}, plan: StepsPlan = {}, width = 1440) {
  const entry = rule ? entryOf(rule, fields) : stepsEntry(fields);
  const mounted = await stepsAt(observer, width, { steps: stepsAnswer(entry), text: { draft: DRAFT, text: TEXT, expect: "e".repeat(64) }, ...plan }, query);
  await vi.waitFor(() => expect(document.querySelector("[data-step-view]")).not.toBeNull());
  return mounted;
}

const bar = () => document.querySelector<HTMLElement>("[data-next]");
const words = () => bar()?.querySelector("p")?.textContent?.replace(/\s+/g, " ").trim();
const go = () => bar()!.querySelector<HTMLButtonElement>("[data-next-go]");
const posts = (fetcher: { mock: { calls: unknown[][] } }) => fetcher.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "POST").map(([path]) => path);

describe("the next line", () => {
  it("lists its reasons under the sentence", async () => {
    await mountWithApp(NextLine, { said: "assemble again.", reasons: ["One.", "Two."] });
    expect([...document.querySelectorAll("[data-next-reason]")].map((found) => found.textContent)).toEqual(["One.", "Two."]);
  });
});

describe("a draft's next line", () => {
  it.each(Object.entries(NEXT) as [NextRule, { step: string | null; label: string | null }][])("says %s and offers its button", async (rule, { label }) => {
    await at(rule);
    expect(words()).toBe(`Next: the ${rule} sentence.`);
    expect(go()?.textContent?.trim() ?? null).toBe(label);
  });

  it("opens the step it names, and writes nothing", async () => {
    const { router, fetcher } = await at("review-stale");
    fetcher.mockClear();
    go()!.click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("report");
    expect(posts(fetcher)).toEqual([]);
    expect(words()).toBe("Next: the review-stale sentence.");
    expect(go()).toBeNull();
  });

  it("follows the result line over the draft's text", async () => {
    await at("render");
    const line = document.querySelector("[data-result-line]")!;
    expect(line.compareDocumentPosition(bar()!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(bar()!.compareDocumentPosition(document.querySelector("[data-document]")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it.each(["report", "render", "outline"])("comes first on the %s step", async (step) => {
    await at("unwritten", `?step=${step}`);
    expect(document.querySelector("[data-step-view]")!.firstElementChild).toBe(bar());
  });

  it("comes first where an unfinished draft's text is not shown", async () => {
    await at("expanding", "", { stage: "expanding" });
    expect(document.querySelector("[data-step-view]")!.firstElementChild).toBe(bar());
  });

  it("shows over a dossier file too", async () => {
    await at("render", "?step=scope");
    expect(document.querySelectorAll("[data-next]")).toHaveLength(1);
  });

  it("is absent while the steps are not known", async () => {
    await at(null);
    expect(bar()).toBeNull();
  });

  it("is absent while the guide strip shows", async () => {
    await at("unwritten", "", {}, { text: { draft: DRAFT, text: "# Twins\n", expect: "e".repeat(64) } });
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
    expect(bar()).toBeNull();
  });

  it("is absent while a skeleton is planned", async () => {
    await at("skeleton-planned", "", { stage: "skeleton-planned" });
    expect(document.querySelector("[data-prep-strip]")).not.toBeNull();
    expect(bar()).toBeNull();
  });

  it("is absent while the agent holds the draft", async () => {
    await at("render");
    useAgentStore().$patch({ session: { ...SESSION, binding: binding(DRAFT) } });
    await settle();
    expect(bar()).toBeNull();
  });

  it("follows the steps' next answer without a reload", async () => {
    await at("review-stale");
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: entryOf("findings"), problem: null };
    await settle();
    expect(words()).toBe("Next: the findings sentence.");
  });

  it("hands the draft to the agent, and sends no prompt", async () => {
    const { fetcher } = await at("unwritten");
    useAgentStore().$patch({ session: { ...SESSION } });
    await settle();
    fetcher.mockClear();
    go()!.click();
    await settle();
    expect(posts(fetcher)).toEqual(["/api/agent/scope"]);
  });

  it("says why the draft cannot be handed over yet", async () => {
    await at("unwritten");
    expect(go()!.disabled).toBe(true);
    useAgentStore().$patch({ session: { ...SESSION }, superseded: true });
    await settle();
    expect(go()!.disabled).toBe(true);
    expect(document.getElementById(go()!.getAttribute("aria-describedby")!)!.textContent).toBe("This conversation is open in another tab.");
  });

  it("says why a hand-over was refused", async () => {
    await at("unwritten", "", {}, { scope: { status: 409, body: { detail: "Held elsewhere." } } });
    useAgentStore().$patch({ session: { ...SESSION } });
    await settle();
    go()!.click();
    await settle();
    expect(bar()!.parentElement!.querySelector("[data-next-problem]")!.textContent).not.toBe("");
  });

  it("asks first when the agent writes another draft", async () => {
    const { fetcher } = await at("unwritten");
    useAgentStore().$patch({ session: { ...SESSION, binding: binding("content/drafts/dt-overview/other.md") } });
    await settle();
    fetcher.mockClear();
    go()!.click();
    await settle();
    expect(posts(fetcher)).toEqual([]);
    (document.querySelector("[data-move-grant]")!.previousElementSibling as HTMLElement).click();
    await settle();
    expect(document.querySelector("[data-move-grant]")).toBeNull();
    go()!.click();
    await settle();
    document.querySelector<HTMLElement>("[data-move-grant]")!.click();
    await settle();
    expect(posts(fetcher)).toEqual(["/api/agent/scope"]);
  });

  it("asks to save unsaved text first, and hands over once it is saved", async () => {
    const { fetcher, wrapper } = await at("unwritten");
    useAgentStore().$patch({ session: { ...SESSION } });
    buffers.set(bufferKey(DRAFT, "steering.md"), { text: "# Mine\n", expect: "0".repeat(64) });
    await settle();
    fetcher.mockClear();
    go()!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("[role=dialog] h2")!.textContent).toBe("Save your changes first?");
    expect(posts(fetcher)).toEqual([]);
    const asked = wrapper.findComponent(SaveFirstDialog);
    asked.vm.$emit("close");
    await settle();
    expect(document.querySelector("[role=dialog]")).toBeNull();
    go()!.click();
    await settle();
    buffers.clear();
    wrapper.findComponent(SaveFirstDialog).vm.$emit("saved");
    await settle();
    expect(posts(fetcher)).toEqual(["/api/agent/scope"]);
  });

  it("goes to the missing citation even after a run that found none", async () => {
    await at("gate");
    useOutcomeStore().say(DRAFT, { state: "ok", text: "Saved.", expect: "e".repeat(64), entry: null, unknown: [] });
    useStepsStore().drafts[DRAFT]!.entry!.gate!.unknown = [{ line: 5, citekey: KEY, status: null }];
    await settle();
    go()!.click();
    await settle();
    expect(document.querySelector("[data-read-side] [data-target]")!.textContent).toContain("Two");
  });

  it("opens the draft for a missing citation from another step", async () => {
    const { router } = await at("gate", "?step=report");
    expect(go()!.textContent!.trim()).toBe("Open Content");
    go()!.click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("content");
  });

  it("leaves the missing citation to one line", async () => {
    await at("gate");
    expect(document.querySelector("[data-result-line]")!.textContent!.trim()).toBe("");
    unmountAll();
    observer = stubLanding();
    await at("scope");
    expect(document.querySelector("[data-result-line]")!.textContent).toContain("is not a parsed paper");
  });
});

describe("the next badge in the step panel", () => {
  const badges = () => [...document.querySelectorAll("[data-step-next]")].map((found) => found.closest("[data-step-id]")!.getAttribute("data-step-id"));

  it("marks the step the next line names, and keeps that step's own mark for a screen reader", async () => {
    await at("review-stale");
    expect(badges()).toEqual(["report"]);
    const button = stepButton("report");
    expect(button.querySelector("[data-step-next]")!.textContent).toBe("next");
    expect(button.textContent!.replace(/\s+/g, " ")).toContain("done, next");
  });

  it("marks the skeleton while it waits to be read", async () => {
    await at("skeleton", "?step=content", { stage: "skeleton" });
    expect(badges()).toEqual(["skeleton"]);
    expect(stepButton("skeleton").querySelector(".sr-only")!.textContent).toContain("ready to expand");
  });

  it("shows the badge in place of a step's count, which a screen reader still hears", async () => {
    await mountWithApp(StepMenu, { advanced: false, ticked: ["skeleton"], current: "content", entry: entryOf("skeleton", { stage: "skeleton" }), asides: { skeleton: "3 to settle" }, next: "skeleton" });
    const aside = stepButton("skeleton").querySelector("[data-step-aside]")!;
    expect([aside.classList.contains("sr-only"), aside.textContent!.trim()]).toEqual([true, ", 3 to settle"]);
    expect(badges()).toEqual(["skeleton"]);
  });

  it.each(["done", "unchecked"] as const)("marks nothing for %s", async (rule) => {
    await at(rule);
    expect(badges()).toEqual([]);
  });

  it("marks nothing for a step the author has not added, and the bar still names it", async () => {
    await at("library-changed");
    expect(stepButton("upkeep")).toBeNull();
    expect(badges()).toEqual([]);
    expect(go()!.textContent!.trim()).toBe("Open Upkeep");
  });

  it("goes with the bar", async () => {
    await at("render");
    expect(badges()).toEqual(["render"]);
    useAgentStore().$patch({ session: { ...SESSION, binding: binding(DRAFT) } });
    await settle();
    expect(badges()).toEqual([]);
  });

  it("shows in the Steps tab on a phone", async () => {
    await at("render", "?pane=rail", {}, {}, 390);
    expect(badges()).toEqual(["render"]);
  });
});
