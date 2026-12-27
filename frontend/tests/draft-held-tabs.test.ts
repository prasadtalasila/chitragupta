import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";

import { disk, draftAt, editing, editor, HELD, inactive, later, NOTHING, own, pressed, readText, reason, reset, ticks, timed, type } from "./held-dom";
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
});
