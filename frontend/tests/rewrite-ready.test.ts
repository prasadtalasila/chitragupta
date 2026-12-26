import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { settle } from "./agent-dom";
import { answer } from "./corpus-data";
import { bar, button, CHAPTER, deferred, mine, names, opened, refusal, REFUSED, select, sentTo, setUp, tearDown, text, view, world } from "./rewrite-dom";

const chunk = vi.hoisted(() => {
  let arrive!: () => void;
  const held = new Promise<void>((resolve) => (arrive = resolve));
  return { held, arrive: () => arrive() };
});
vi.mock("@/cards/rewrite/RewriteBar.vue", async (original) => {
  await chunk.held;
  return original();
});

const ASK = "/api/agent/rewrite";
const LIST = "/api/draft/actions/list";
const FULL = ["Tighten", "Clarify", "Add citation", "Ask for…", "Copy to…", "Move to…", "Edit actions"];
const DAMAGED = "content/style/actions.json is damaged and cannot be read.";
const rows = (actions: object[]) => answer({ command: "c", version: "1", notes: [], verb: "draft actions list", actions });
const turn = () => new Promise((done) => setTimeout(done, 20));
const lists = () => vi.mocked(fetch).mock.calls.filter(([path]) => path === LIST).length;

function pointer(target: Element): boolean {
  return target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
}

beforeEach(setUp);
afterEach(() => {
  vi.useRealTimers();
  tearDown();
});

describe("the bar over the editor", () => {
  it("opens only once its rewrite part has loaded and the actions are read, and then holds every button", async () => {
    const list = deferred();
    world.replies[LIST] = [list.reply];
    const mounting = opened();
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    const from = view().state.doc.toString().indexOf("ends here");
    view().dispatch({ selection: { anchor: from, head: from + 9 } });
    const seen: string[][] = [];
    const look = async () => {
      await turn();
      if (bar()) seen.push(names(bar()));
    };
    await look();
    chunk.arrive();
    await look();
    list.done(rows(world.rows));
    await look();
    await mounting;
    expect(seen).toEqual([FULL]);
  });

  it("opens without the actions 5 s after it asked for them, and takes them in when they come", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const list = deferred();
    world.replies[LIST] = [list.reply];
    const mounting = opened();
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    await mounting;
    await select("ends here");
    await vi.advanceTimersByTimeAsync(2_000);
    expect(bar()).toBeNull();
    await vi.advanceTimersByTimeAsync(3_000);
    await settle();
    expect(names(bar())).toEqual(["Ask for…", "Copy to…", "Move to…", "Edit actions"]);
    list.done(rows(world.rows));
    await settle();
    expect(names(bar())).toEqual(FULL);
  });

  it("asks for the actions when the editor opens, not at the first selection", async () => {
    await opened();
    expect(lists()).toBe(1);
    expect(bar()).toBeNull();
    await select("ends here");
    expect(names(bar())).toEqual(FULL);
    expect(lists()).toBe(2);
  });

  it("asks for none in Read view until Edit is opened, nor for a dossier's file", async () => {
    const { mode } = await opened("read");
    expect(lists()).toBe(0);
    mode.value = "edit";
    await vi.waitFor(() => expect(lists()).toBe(1));
    tearDown();
    setUp();
    await opened("edit", { name: "scope.md" });
    expect(lists()).toBe(0);
  });

  it("opens with the problem when the actions cannot be read, and brings none into the open bar", async () => {
    world.replies[LIST] = [() => refusal(DAMAGED)];
    await opened();
    await select("ends here");
    expect(names(bar())).toEqual(["Ask for…", "Copy to…", "Move to…", "Edit actions"]);
    expect(text(bar()!.querySelector("[role=alert]"))).toBe(DAMAGED);
    const again = deferred();
    world.replies[LIST] = [again.reply];
    view().dispatch({ selection: { anchor: 0 } });
    await settle();
    await select("ends here");
    expect(bar()).toBeNull();
    again.done(rows(world.rows));
    await settle();
    expect(names(bar())).toEqual(FULL);
  });

  it("waits for a LaTeX draft's too", async () => {
    const list = deferred();
    world.replies[LIST] = [list.reply];
    await opened("edit", { draft: CHAPTER });
    await select("ends here");
    expect(bar()).toBeNull();
    list.done(rows(world.rows));
    await settle();
    expect(names(bar())).toEqual([...FULL.slice(0, 4), "Edit actions"]);
  });
});

describe("a click just after the open bar changed by itself", () => {
  const soon = (ms: number) => vi.spyOn(performance, "now").mockReturnValue(performance.now() + ms);

  it("does nothing on a button that came where a reason was, and works a moment later", async () => {
    const { agent } = await opened();
    agent.running = true;
    await select("ends here");
    await turn();
    agent.running = false;
    await settle();
    pointer(button(bar(), "Tighten"));
    pointer(button(bar(), "Copy to…"));
    await settle();
    expect(text(bar()!.querySelector("[data-ignored]"))).toBe("The bar just changed. Press again.");
    expect(sentTo(ASK)).toEqual([]);
    expect(document.querySelector("[data-carry-dialog]")).toBeNull();
    soon(600);
    pointer(button(bar(), "Tighten"));
    await settle();
    expect(sentTo(ASK)).toHaveLength(1);
  });

  it("works at once from the keyboard, and after a new selection", async () => {
    const { agent } = await opened();
    agent.running = true;
    await select("ends here");
    agent.running = false;
    await settle();
    world.replies[ASK] = [() => refusal(REFUSED)];
    button(bar(), "Tighten").click();
    await settle();
    expect(sentTo(ASK)).toHaveLength(1);
    tearDown();
    setUp();
    await opened();
    await select("ends here.\n\nThen");
    await select("ends here");
    pointer(button(bar(), "Tighten"));
    await settle();
    expect(sentTo(ASK)).toHaveLength(1);
  });

  it("is ignored too when My actions came or went", async () => {
    await opened();
    const list = deferred();
    world.replies[LIST] = [list.reply];
    await select("ends here");
    await turn();
    list.done(rows([...world.rows, mine("Numbers first")]));
    await settle();
    expect(names(bar())).toContain("My actions ▾");
    pointer(button(bar(), "Ask for…"));
    await settle();
    expect(document.querySelector("[data-rewrite-form]")).toBeNull();
  });

  it("is never ignored in Read view", async () => {
    const { agent } = await opened("read");
    document.getSelection()!.selectAllChildren(document.querySelector("[data-read] p")!);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    agent.$patch({ session: { ...agent.session!, binding: { draft: "content/drafts/dt-overview/survey.md", new: false, snapshot: "s", gate: "unchecked" } } });
    await settle();
    expect(bar()!.textContent).toContain("Move:");
    pointer(button(bar(), "Copy to…"));
    await vi.waitFor(() => expect(document.querySelector("[data-carry-dialog]")).not.toBeNull());
  });
});
