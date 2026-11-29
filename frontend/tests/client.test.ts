import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken, getJson, getStatus, Refusal, STORAGE_KEY, takeToken } from "@/api/client";

function fakeWindow(hash: string, storage: Partial<Storage> | "throws" = {}) {
  const store = new Map<string, string>();
  const base = {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => void store.set(key, value),
  };
  const win = {
    location: { hash, pathname: "/" },
    history: { replaceState: vi.fn() },
  } as unknown as Window;
  Object.defineProperty(win, "sessionStorage", {
    get() {
      if (storage === "throws") throw new Error("denied");
      return { ...base, ...storage };
    },
  });
  return win;
}

function throwing(): never {
  throw new Error("quota");
}

function answer(body: unknown, ok = true, status = 200) {
  return vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body) });
}

describe("takeToken", () => {
  it("takes the token from the fragment, stores it and clears the fragment", () => {
    const win = fakeWindow("#token=abc");
    expect(takeToken(win)).toBe("abc");
    expect(win.history.replaceState).toHaveBeenCalledWith(null, "", "/");
    expect(takeToken(fakeWindow("", win.sessionStorage))).toBe("abc");
  });

  it("recalls a stored token when the fragment is a route", () => {
    const win = fakeWindow("#/", { getItem: () => "stored" });
    expect(takeToken(win)).toBe("stored");
    expect(win.history.replaceState).not.toHaveBeenCalled();
  });

  it("returns null with no fragment token and nothing stored", () => {
    expect(takeToken(fakeWindow(""))).toBeNull();
  });

  it("returns null for an empty fragment token and still clears the fragment", () => {
    const win = fakeWindow("#token=", { getItem: () => "stored" });
    expect(takeToken(win)).toBeNull();
    expect(win.history.replaceState).toHaveBeenCalled();
  });

  it("uses the fragment token when storage refuses the write", () => {
    expect(takeToken(fakeWindow("#token=abc", { setItem: throwing }))).toBe("abc");
  });

  it("returns null when storage refuses the read", () => {
    expect(takeToken(fakeWindow("", { getItem: throwing }))).toBeNull();
  });

  it("works when sessionStorage itself is denied", () => {
    expect(takeToken(fakeWindow("#token=abc", "throws"))).toBe("abc");
    expect(takeToken(fakeWindow("", "throws"))).toBeNull();
  });

  it("stores under the key the server-side launch page documents", () => {
    expect(STORAGE_KEY).toBe("chitragupta.token");
  });
});

describe("getJson", () => {
  beforeEach(() => {
    adoptToken(fakeWindow("#token=abc"));
  });

  it("sends the bearer header, uncached, and returns the body", async () => {
    const fetcher = answer({ project: "p", version: "1" });
    vi.stubGlobal("fetch", fetcher);
    await expect(getStatus()).resolves.toEqual({ project: "p", version: "1" });
    expect(fetcher).toHaveBeenCalledWith("/api/status", {
      headers: { Authorization: "Bearer abc" },
      cache: "no-store",
    });
  });

  it("refuses with the status code when the server says no", async () => {
    vi.stubGlobal("fetch", answer(null, false, 401));
    await expect(getJson("/api/status")).rejects.toMatchObject({ code: "401" });
  });

  it("refuses with 'no answer' when the request fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await expect(getJson("/api/status")).rejects.toMatchObject({ code: "no answer" });
  });

  it("refuses without calling the server when there is no token", async () => {
    const fetcher = answer({});
    vi.stubGlobal("fetch", fetcher);
    adoptToken(fakeWindow(""));
    await expect(getJson("/api/status")).rejects.toBeInstanceOf(Refusal);
    await expect(getJson("/api/status")).rejects.toMatchObject({ code: "no token" });
    expect(fetcher).not.toHaveBeenCalled();
  });
});
