import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import { type OnDisk, useDisk } from "@/editor/useDisk";

describe("a file another write changed", () => {
  it("is read again when a save answers during the read, so the older text is never shown", async () => {
    const fingerprint = ref("a");
    const answers: OnDisk[] = [{ text: "old", expect: "b" }, { text: "saved", expect: "c" }];
    const read = vi.fn(async () => {
      const found = answers.shift()!;
      if (found.text === "old") fingerprint.value = "c";
      return found;
    });
    const take = vi.fn();
    const told = vi.fn();
    const { moved, theirs } = useDisk({ read, loaded: () => Promise.resolve(), text: () => "saved", expect: fingerprint, dirty: ref(true), take, told });
    expect(await moved()).toBe(true);
    expect(told.mock.calls).toEqual([[{ text: "saved", expect: "c" }]]);
    expect(take).not.toHaveBeenCalled();
    expect(theirs.value).toBeNull();
  });

  it.each([
    ["the file is taken", "their words", "b"],
    ["the file is again what the editor opened", "first", "a"],
  ])("offers no choice any more once %s", async (_, now, fingerprint) => {
    const dirty = ref(true);
    let found: OnDisk = { text: "their words", expect: "b" };
    const take = vi.fn();
    const { moved, theirs, problem } = useDisk({ read: () => Promise.resolve(found), loaded: () => Promise.resolve(), text: () => "mine", expect: ref("a"), dirty, take, told: () => undefined });
    await moved();
    expect([theirs.value, problem.value]).toEqual([found, "This file changed on disk while you were typing. Your text is kept here, unsaved."]);
    found = { text: now, expect: fingerprint };
    dirty.value = fingerprint === "a";
    await moved();
    expect([theirs.value, problem.value]).toEqual([null, null]);
    expect(take).toHaveBeenCalledTimes(fingerprint === "b" ? 1 : 0);
  });

  it("leaves another problem where it stands while the file is the one opened", async () => {
    const { moved, problem } = useDisk({ read: () => Promise.resolve({ text: "first", expect: "a" }), loaded: () => Promise.resolve(), text: () => "mine", expect: ref("a"), dirty: ref(true), take: vi.fn(), told: () => undefined });
    problem.value = "The agent is writing this draft.";
    await moved();
    expect(problem.value).toBe("The agent is writing this draft.");
  });
});
