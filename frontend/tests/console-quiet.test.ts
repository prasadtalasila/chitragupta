import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";
import { logged, useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";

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
  });
});
