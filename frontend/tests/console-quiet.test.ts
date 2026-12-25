import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";
import { logged, useConsoleStore } from "@/stores/console";
import { CONSOLE_OPEN_KEY, useLayoutStore } from "@/stores/layout";

import { GATE } from "./steps-data";

const REFUSED = new Refusal("conflict", "", { reason: "conflict", message: "The draft changed on disk.", exit_code: 1 });

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

describe("a quiet run", () => {
  it("logs a run without opening the console when asked not to", async () => {
    const layout = useLayoutStore();
    layout.setConsoleOpen(false);
    await logged("draft gate", Promise.resolve(GATE), { open: false });
    await expect(logged("draft gate", Promise.reject(REFUSED), { open: false })).rejects.toBe(REFUSED);
    expect(useConsoleStore().entries).toHaveLength(2);
    expect(layout.consoleShown).toBe(false);
    expect(useConsoleStore().unread).toBe(true);
  });

  it("opens the console for a run with nowhere else to answer, without keeping that as the person's choice", async () => {
    const layout = useLayoutStore();
    await logged("doctor", Promise.resolve(GATE));
    expect(layout.consoleShown).toBe(true);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBeNull();
    layout.setConsoleOpen(false);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBe("false");
  });
});

describe("the console in a new browser", () => {
  it.each([[null, false], ["true", true], ["false", false]] as const)("with %s kept starts open: %s", (kept, open) => {
    if (kept !== null) localStorage.setItem(CONSOLE_OPEN_KEY, kept);
    expect(useLayoutStore().consoleShown).toBe(open);
  });
});
