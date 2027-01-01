import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useCheckRuns } from "@/checks/runs";

import { check } from "./checks-dom";
import { answer } from "./corpus-data";
import { figuresAt, flow, looked, LIST, LOOK, pictured, reset, RESULTS, row, server } from "./figures-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { button, ENVELOPE, find, pageAt, press, refused, type Reply, shown, unfold, words, wrote } from "./pages-dom";
import { stepsAnswer, stepsEntry } from "./steps-data";
import { DRAFT } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
});

const later = () => {
  const waiting: ((value: unknown) => void)[] = [];
  return { waiting, reply: (() => new Promise((settle) => waiting.push(settle))) as Reply };
};

async function agentWrites(): Promise<void> {
  const agent = useAgentStore();
  agent.$patch({ items: [...agent.items, { kind: "rollback", rollback: { draft: DRAFT } }] as never });
  await shown();
}

const FILE = "/api/draft/dossier/file?";
const file: Reply = (path) => answer({ draft: DRAFT, name: new URLSearchParams(path.split("?")[1]).get("name"), text: "# Text\n", expect: "e".repeat(64), editable: true });

describe("a page of the draft after the agent wrote", () => {
  it("reads the figures again, and drops an answer that comes too late", async () => {
    const { asked } = await figuresAt(observer);
    const before = asked(LIST).length;
    await agentWrites();
    expect(asked(LIST).length).toBe(before + 1);
  });

  it("reads the open notes again, the evidence with its section", async () => {
    const brief: Reply = () => answer({ ...ENVELOPE, verb: "draft dossier brief", dossier: "d", section: "One", evidence: "e", check: false, blocks: [], missing: [] });
    const sections: Reply = () => answer({ ...ENVELOPE, verb: "draft dossier sections", draft: DRAFT, citekeys: false, sections: [], table: null, written: null, unattributed: [], recorded: [] });
    const { asked } = await pageAt(observer, "step=working-notes&tab=evidence&part=One", { [FILE]: file, "/api/draft/dossier/brief?": brief, "/api/draft/dossier/sections?": sections });
    await agentWrites();
    expect([asked("/api/draft/dossier/brief?").length, asked("/api/draft/dossier/sections?").length]).toEqual([2, 2]);
  });

  it("reads the upkeep jobs again", async () => {
    const upkeep: Reply = () => answer({ ...ENVELOPE, verb: "draft dossier upkeep", draft: DRAFT, jobs: [] });
    const { asked } = await pageAt(observer, "step=upkeep", { "/api/draft/dossier/upkeep?": upkeep });
    await agentWrites();
    expect(asked("/api/draft/dossier/upkeep?")).toHaveLength(2);
  });
});

describe("the notes' own editor", () => {
  it("follows the toolbar and Escape, and reads the steps again after a save and a stamp", async () => {
    const { asked, router } = await pageAt(observer, "step=working-notes&tab=steering", {
      [FILE]: file,
      "/api/draft/dossier/file": () => answer({ draft: DRAFT, name: "steering.md", expect: "f".repeat(64), snapshot: null, agent_bound: false }),
    });
    await press("[data-mode=edit][data-tool]");
    expect(router.currentRoute.value.query.mode).toBe("edit");
    await vi.waitFor(() => expect(find(".cm-content")).not.toBeNull());
    let steps = asked("steps=true").length;
    await press("[data-editor-save]");
    await vi.waitFor(() => expect(asked("steps=true").length).toBeGreaterThan(steps));
    steps = asked("steps=true").length;
    await press("[data-gate]");
    await vi.waitFor(() => expect(asked("steps=true").length).toBeGreaterThan(steps));
    find("[data-edit-side]").dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await shown();
    expect(router.currentRoute.value.query.mode).toBeUndefined();
  });
});

describe("answers on Figures that come at an odd time", () => {
  it("keeps the newest list when two were asked for", async () => {
    const { waiting, reply } = later();
    await figuresAt(observer, { [LIST]: reply });
    await agentWrites();
    const listOf = (name: string) => answer({ ...ENVELOPE, verb: "figure list", draft: DRAFT, folder: "f", layouts: [], figures: [flow({ name })], missing: [], conventions: { name: null, offered: false, said: "" } });
    waiting[1]!(await listOf("figures/new"));
    await shown();
    waiting[0]!(await listOf("figures/old"));
    await shown();
    expect(row("figures/new")).not.toBeNull();
    expect(row("figures/old")).toBeNull();
  });

  it("says nothing of a page that was left while it was read", async () => {
    const { waiting, reply } = later();
    const { router } = await figuresAt(observer, { [RESULTS]: reply });
    await router.replace("/drafts/dt-overview/survey?step=tokens");
    waiting[0]!(await refused("late"));
    await shown();
    expect(find("[data-figures-problem]")).toBeNull();
  });

  it("reads again after a check whose result could not be read, and ignores another check's end", async () => {
    server.layout = check("figure");
    const { asked } = await figuresAt(observer);
    const before = asked(LIST).length;
    const runs = useCheckRuns().of(DRAFT);
    runs.ended = { aid: "uncited", several: false, making: false, halted: false, checks: null };
    await shown();
    expect(asked(LIST).length).toBe(before);
    runs.ended = { aid: "figure", several: false, making: false, halted: false, checks: null };
    await shown();
    expect(asked(LIST).length).toBe(before + 1);
  });

  it("draws a picture once however often Look is pressed", async () => {
    const { waiting, reply } = later();
    const { bodies } = await figuresAt(observer, { [LOOK]: reply });
    await press(button("Look"));
    expect(words(row("figures/flow").querySelector("[aria-disabled]"))).toBe("Drawing it…");
    await press(button("Drawing it…"));
    expect(bodies(LOOK)).toHaveLength(1);
    server.list.figures = [pictured("a")];
    waiting[0]!(await looked("wrote"));
    await shown();
    expect(row("figures/flow").querySelector("img")).not.toBeNull();
  });

  it("draws the picture again when the agent redraws the figure at the same path", async () => {
    server.list.figures = [pictured("a")];
    let png = "first";
    await figuresAt(observer, { "/api/output?": () => Promise.resolve(new Response(png, { status: 200, headers: { "content-type": "image/png" } })) });
    const src = () => row("figures/flow").querySelector("img")?.src;
    const first = src();
    expect(first).toContain("base64");
    [png, server.list.figures] = ["second", [pictured("b")]];
    await agentWrites();
    expect(src()).toContain("base64");
    expect(src()).not.toBe(first);
    server.list.figures = [flow()];
    await agentWrites();
    expect(src()).toBeUndefined();
    expect(button("Look")).toBeDefined();
  });

  it("shows the newest picture when an older one comes after it", async () => {
    const { waiting, reply } = later();
    const image = (text: string) => new Response(text, { status: 200, headers: { "content-type": "image/png" } });
    server.list.figures = [pictured("a")];
    await figuresAt(observer, { "/api/output?": reply });
    server.list.figures = [pictured("b")];
    await agentWrites();
    waiting[1]!(image("new"));
    await shown();
    const newest = row("figures/flow").querySelector("img")!.src;
    waiting[0]!(await refused("late", 404));
    await shown();
    expect(row("figures/flow").querySelector("img")!.src).toBe(newest);
    expect(row("figures/flow").querySelector("[role=alert]")).toBeNull();
    server.list.figures = [pictured("c")];
    await agentWrites();
    server.list.figures = [flow()];
    await agentWrites();
    waiting[2]!(image("late"));
    await shown();
    expect(row("figures/flow").querySelector("img")).toBeNull();
  });

  it("offers the forms under More with no figure to start from", async () => {
    server.list = { ...server.list, figures: [] };
    await figuresAt(observer);
    await unfold("[data-figures-more]");
    await press('[data-run="GET /api/figure/check"]');
    expect(find<HTMLInputElement>("#command-field-figure").value).toBe("");
  });
});

describe("the skeleton's stage", () => {
  it.each(["skeleton", "expanding"] as const)("reads the steps again once it moved from %s", async (from) => {
    const plan = { steps: stepsAnswer(stepsEntry({ stage: from, skeleton: true })) };
    const { asked } = await pageAt(observer, "step=skeleton", { "/api/draft/dossier/stage": () => wrote({ verb: "draft dossier stage", stage: "expanding" }) }, plan);
    await unfold("[data-skeleton-more]");
    const stage = find<HTMLSelectElement>("[data-skeleton-more] select");
    stage.value = "expanding";
    stage.dispatchEvent(new Event("change"));
    find<HTMLFormElement>("[data-skeleton-more] form").requestSubmit();
    await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull());
    const steps = asked("steps=true").length;
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(asked("steps=true").length).toBeGreaterThan(steps));
  });
});
