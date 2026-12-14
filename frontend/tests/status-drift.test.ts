import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getDrift } from "@/api/landing";
import { useStatusStore } from "@/stores/status";

import { DRIFT, driftAnswer } from "./landing-data";

vi.mock("@/api/landing", () => ({ getDrift: vi.fn() }));

const asked = vi.mocked(getDrift);

function later<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => (resolve = done));
  return { promise, resolve };
}

beforeEach(() => {
  setActivePinia(createPinia());
  asked.mockReset();
});

describe("the drift read", () => {
  it("shares an ask already out, then asks once more for what changed meanwhile", async () => {
    const first = later<ReturnType<typeof driftAnswer>>();
    asked.mockReturnValueOnce(first.promise).mockResolvedValueOnce(driftAnswer([DRIFT[0]!]));
    const status = useStatusStore();
    const one = status.loadDrift();
    const two = status.loadDrift();
    const three = status.loadDrift();
    expect(asked).toHaveBeenCalledTimes(1);
    first.resolve(driftAnswer());
    await Promise.all([one, two, three]);
    expect(asked).toHaveBeenCalledTimes(2);
    expect(status.driftState).toBe("ready");
    expect(status.drift).toHaveLength(1);
  });
});
