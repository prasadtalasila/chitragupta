import { describe, expect, it, vi } from "vitest";

import { readItem, removeItem, storageOf, writeItem } from "@/lib/storage";

function throwing(): never {
  throw new Error("denied");
}

function memory(): Storage {
  const store = new Map<string, string>();
  return {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => void store.set(key, value),
    removeItem: (key: string) => void store.delete(key),
  } as Storage;
}

describe("storageOf", () => {
  it("returns the window's storage of either kind", () => {
    expect(storageOf(window, "localStorage")).toBe(window.localStorage);
    expect(storageOf(window, "sessionStorage")).toBe(window.sessionStorage);
  });

  it("returns null when reading the storage throws", () => {
    const win = {} as Window;
    Object.defineProperty(win, "localStorage", { get: throwing });
    expect(storageOf(win, "localStorage")).toBeNull();
  });
});

describe("readItem, writeItem and removeItem", () => {
  it("write, read back and remove a value", () => {
    const storage = memory();
    writeItem(storage, "k", "v");
    expect(readItem(storage, "k")).toBe("v");
    removeItem(storage, "k");
    expect(readItem(storage, "k")).toBeNull();
  });

  it("treat a missing storage as empty and ignore writes", () => {
    expect(readItem(null, "k")).toBeNull();
    expect(() => writeItem(null, "k", "v")).not.toThrow();
    expect(() => removeItem(null, "k")).not.toThrow();
  });

  it("never throw when the storage does", () => {
    const storage = { getItem: vi.fn(throwing), setItem: vi.fn(throwing), removeItem: vi.fn(throwing) };
    expect(readItem(storage as unknown as Storage, "k")).toBeNull();
    expect(() => writeItem(storage as unknown as Storage, "k", "v")).not.toThrow();
    expect(() => removeItem(storage as unknown as Storage, "k")).not.toThrow();
    expect(storage.setItem).toHaveBeenCalled();
  });
});
