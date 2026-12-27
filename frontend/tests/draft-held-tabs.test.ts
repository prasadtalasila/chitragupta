import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick, watch } from "vue";

import { buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useHoldsStore } from "@/stores/holds";

import { disk, draftAt, editing, editor, HELD, hold, inactive, later, NOTHING, own, pressed, readText, REPLIES, reason, reset, ticks, timed, type } from "./held-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { button, find, press, shown, words } from "./pages-dom";
import { DRAFT } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
  ticks.clear();
  vi.restoreAllMocks();
});

describe("a draft an agent of another tab holds", () => {
  it("opens in Read when the page is loaded, or a second tab is open, while the agent holds the draft", async () => {
    timed();
    disk.elsewhere = true;
    await draftAt(observer, "step=content&mode=edit");
    expect([pressed(), editing(), inactive("edit")]).toEqual([["read"], null, true]);
    expect(reason()).toBe("The agent is writing this draft from another tab. Take it back there to edit it.");
    disk.elsewhere = false;
    await later();
    expect([pressed(), inactive("edit"), reason()]).toEqual([["read"], false, null]);
  });

  it("keeps text left unsaved in another tab, and offers it after Take back", async () => {
    await draftAt(observer, "step=content&mode=edit");
    await type("Mine. ");
    disk.elsewhere = true;
    window.dispatchEvent(new StorageEvent("storage", { key: "another" }));
    await shown();
    expect(pressed()).toEqual(["edit"]);
    window.dispatchEvent(new StorageEvent("storage", { key: "chitragupta.hold" }));
    await shown();
    expect([pressed(), editing()]).toEqual([["read"], null]);
    expect(words(find("[data-kept-text]"))).toBe("You have unsaved text here. It is kept, and you can open it once the draft is taken back.");
    disk.files[NOTHING] = "# Twins\n\nThe agent's.\n";
    disk.elsewhere = false;
    window.dispatchEvent(new Event("focus"));
    await shown();
    await shown();
    expect(readText()).toContain("The agent's.");
    expect(readText()).not.toContain("Mine.");
    await press(button("Open it in Edit"));
    expect((await editor()).state.doc.toString()).toBe("Mine. # Twins\n\nOne.\n\nTwo.\n");
    await vi.waitFor(() => expect(words(find("[data-edit-side]"))).toContain("Your text is kept here, unsaved."));
    expect(find("[data-kept-text]")).toBeNull();
  });

  const THERE = "The agent is writing this draft from another tab. Take it back there to edit it.";

  it("follows the tab that took this one's conversation over, and is given Edit back when that one takes the draft back", async () => {
    timed();
    await draftAt(observer, "step=content");
    await hold();
    disk.elsewhere = true;
    useAgentStore().$patch({ superseded: true });
    await nextTick();
    expect([reason(), inactive("edit"), find("[data-take-back-here]")]).toEqual([THERE, true, null]);
    await shown();
    expect([reason(), find("[data-agent-menu]"), find<HTMLButtonElement>("[data-hand]").disabled]).toEqual([THERE, null, true]);
    disk.elsewhere = false;
    await later();
    expect([reason(), inactive("edit")]).toEqual([null, false]);
  });

  it("stays in Read when a new conversation starts here while the other tab's agent still holds the draft", async () => {
    timed();
    await draftAt(observer, "step=content");
    await hold();
    disk.elsewhere = true;
    useAgentStore().$patch({ superseded: true });
    void useAgentStore().takeOver();
    expect(inactive("edit")).toBe(true);
    await shown();
    own(null);
    await shown();
    expect([reason(), inactive("edit"), pressed()]).toEqual([THERE, true, ["read"]]);
    disk.elsewhere = false;
    await later();
    expect(inactive("edit")).toBe(false);
  });

  it("keeps the newer answer when an older one says the draft is free", async () => {
    const waiting: (() => void)[] = [];
    let slow = false;
    await draftAt(observer, "step=content", { "/api/draft/text?": (path, body) => {
      const found = REPLIES["/api/draft/text?"]!(path, body);
      return slow ? new Promise((done) => waiting.push(() => done(found))) : found;
    } });
    slow = true;
    const holds = useHoldsStore();
    const older = holds.read(DRAFT);
    disk.elsewhere = true;
    const newer = holds.read(DRAFT);
    waiting[1]!();
    await newer;
    waiting[0]!();
    await older;
    await shown();
    expect(reason()).toBe(THERE);
  });

  it("says the draft is held before this tab's own session is known, and who holds it once it is", async () => {
    disk.elsewhere = true;
    await draftAt(observer, "step=content");
    useAgentStore().$patch({ session: null });
    await shown();
    expect(reason()).toBe(HELD);
    own(DRAFT);
    await shown();
    expect(reason()).toBe(HELD);
    disk.elsewhere = false;
    own(null);
    await shown();
    expect(reason()).toBeNull();
  });

  it("reads the text again when the first read of a held draft failed", async () => {
    timed();
    let down = true;
    disk.elsewhere = true;
    await draftAt(observer, "step=content", { "/api/draft/text?": (path, body) => (down ? Promise.reject(new TypeError("offline")) : REPLIES["/api/draft/text?"]!(path, body)) });
    own(DRAFT);
    await shown();
    await shown();
    expect(readText()).toContain("not answering");
    await later();
    expect(readText()).toContain("not answering");
    down = false;
    await later();
    expect(readText()).toContain("Two.");
  });

  it("opens what an old link names, in Read, though the link asks for Edit", async () => {
    disk.elsewhere = true;
    const { router } = await draftAt(observer, "step=style-notes&mode=edit");
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "style", tab: "papers" }));
  });

  it.each([true, false])("goes to Read when a save learns that another tab's agent holds the draft: %s", async (bound) => {
    await draftAt(observer, "step=content&mode=edit", { "/api/draft/text?": REPLIES["/api/draft/text?"]!, "/api/draft/text": (path, body) => {
      const found = REPLIES["/api/draft/text"]!(path, body) as Promise<{ json: () => Promise<object> }>;
      return found.then((one) => ({ ...one, json: async () => ({ ...(await one.json()), agent_bound: bound }) })) as never;
    } });
    await type("Mine. ");
    await press("[data-editor-save]");
    await shown();
    await shown();
    expect([pressed(), reason(), find("[data-kept-text]")]).toEqual([[bound ? "read" : "edit"], bound ? THERE : null, null]);
    expect(disk.files[NOTHING]).toContain("Mine.");
  });

  it.each([
    ["the draft", "step=content&mode=edit", "/api/draft/text", THERE],
    ["a file of its dossier", "step=scope&mode=edit", "/api/draft/dossier/file", "The agent may change scope.md while it writes this draft from another tab. Take the draft back there to edit it."],
  ])("stays in Read when a slow save of %s, answered before another tab handed the draft over, says it is free", async (_, query, route, why) => {
    timed();
    let release!: () => void;
    await draftAt(observer, query, { [`${route}?`]: REPLIES[`${route}?`]!, [route]: (path, body) => {
      const found = REPLIES[route]!(path, body);
      return new Promise((done) => (release = () => done(found)));
    } });
    await type("Mine. ");
    await press("[data-editor-save]");
    disk.elsewhere = true;
    window.dispatchEvent(new StorageEvent("storage", { key: "chitragupta.hold" }));
    await shown();
    expect([pressed(), reason()]).toEqual([["read"], why]);
    const holds = useHoldsStore();
    const said: boolean[] = [];
    const stop = watch(() => holds.elsewhere[DRAFT]!, (held) => said.push(held), { flush: "sync" });
    release();
    await shown();
    await shown();
    expect([pressed(), reason(), inactive("edit"), said]).toEqual([["read"], why, true, []]);
    stop();
    disk.elsewhere = false;
    await later();
    expect(reason()).toBeNull();
  });

  it("forgets a hold that ends while no page of the draft is open", async () => {
    const { router } = await draftAt(observer, "step=content");
    const holds = useHoldsStore();
    holds.elsewhere[DRAFT] = true;
    own(DRAFT);
    await router.push("/activity");
    await shown();
    own(null);
    expect(holds.elsewhere[DRAFT]).toBe(false);
    own(DRAFT);
    disk.elsewhere = true;
    useAgentStore().$patch({ superseded: true });
    await shown();
    expect(holds.elsewhere[DRAFT]).toBe(true);
  });
});
