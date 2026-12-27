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
});
