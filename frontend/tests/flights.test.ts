import { describe, expect, it, vi } from "vitest";

import { Flights } from "@/stores/flights";

function held() {
  const reads: { done: () => void; fail: (error: Error) => void }[] = [];
  const read = () => new Promise<void>((done, fail) => reads.push({ done, fail }));
  return { reads, read };
}

describe("one read at a time per key", () => {
  it("follows a read that fails with the one asked for meanwhile, whose outcome the asker gets", async () => {
    const flights = new Flights();
    const { reads, read } = held();
    const first = flights.ask("k", read);
    const later = flights.ask("k", read);
    reads[0]!.fail(new Error("first"));
    await expect(first).rejects.toThrow("first");
    await vi.waitFor(() => expect(reads).toHaveLength(2));
    reads[1]!.done();
    await expect(later).resolves.toBeUndefined();
  });

  it("gives an ask made during a later read a fresh read, never the old failure", async () => {
    const flights = new Flights();
    const { reads, read } = held();
    const first = flights.ask("k", read);
    const failed = flights.ask("k", read);
    reads[0]!.fail(new Error("first"));
    await first.catch(() => undefined);
    await vi.waitFor(() => expect(reads).toHaveLength(2));
    reads[1]!.fail(new Error("second"));
    await expect(failed).rejects.toThrow("second");
    const third = flights.ask("k", read);
    const fourth = flights.ask("k", read);
    reads[2]!.done();
    await third;
    await vi.waitFor(() => expect(reads).toHaveLength(4));
    reads[3]!.done();
    await expect(fourth).resolves.toBeUndefined();
  });

  it("lets a join share the read that runs, and start one when none does", async () => {
    const flights = new Flights();
    const { reads, read } = held();
    const first = flights.ask("k", read);
    const joined = flights.join("k", read);
    expect(reads).toHaveLength(1);
    reads[0]!.done();
    await Promise.all([first, joined]);
    const alone = flights.join("k", read);
    expect(reads).toHaveLength(2);
    reads[1]!.done();
    await expect(alone).resolves.toBeUndefined();
  });
});
