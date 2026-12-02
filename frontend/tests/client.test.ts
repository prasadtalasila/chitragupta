import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  adoptToken,
  getPayload,
  getStatus,
  Refusal,
  STORAGE_KEY,
  takeToken,
  type Validator,
} from "@/api/client";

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

function emptyAnswer(status: number) {
  const json = () => Promise.reject(new SyntaxError("Unexpected end of JSON input"));
  return vi.fn().mockResolvedValue({ ok: false, status, json });
}

const REFUSAL = {
  verb: "draft gate",
  command: "chitragupta draft gate missing.md",
  version: "7.7.0",
  refusal: { reason: "not_found", message: "missing.md: no such draft", exit_code: 2 },
  notes: [],
};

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

describe("getPayload", () => {
  beforeEach(() => {
    adoptToken(fakeWindow("#token=abc"));
  });

  it("sends the bearer header, uncached, and returns a body that matches the schema", async () => {
    const fetcher = answer({ project: "p", version: "1" });
    vi.stubGlobal("fetch", fetcher);
    await expect(getStatus()).resolves.toEqual({ project: "p", version: "1" });
    expect(fetcher).toHaveBeenCalledWith("/api/status", {
      headers: { Authorization: "Bearer abc" },
      cache: "no-store",
    });
  });

  it("refuses a body with a wrong type, naming the path of the first error", async () => {
    vi.stubGlobal("fetch", answer({ project: 7, version: "1" }));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/project" });
  });

  it("refuses a body with a missing or an extra key at the root", async () => {
    vi.stubGlobal("fetch", answer({ project: "p" }));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/" });
    vi.stubGlobal("fetch", answer({ project: "p", version: "1", extra: true }));
    await expect(getStatus()).rejects.toThrow("refused: shape: /");
  });

  it("refuses a body that is not an object", async () => {
    vi.stubGlobal("fetch", answer(["p", "1"]));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/" });
  });

  it("refuses a body that is not JSON as a shape at the root", async () => {
    const json = () => Promise.reject(new SyntaxError("Unexpected token <"));
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, json }));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/" });
  });

  it("names the root when a validator reports no errors", async () => {
    const validate = (() => false) as unknown as Validator<never>;
    vi.stubGlobal("fetch", answer({}));
    await expect(getPayload("/api/x", validate)).rejects.toMatchObject({ detail: "/" });
  });

  it("refuses with the reason and message of a refusal document", async () => {
    vi.stubGlobal("fetch", answer(REFUSAL, false, 404));
    await expect(getStatus()).rejects.toMatchObject({
      code: "not_found",
      detail: "missing.md: no such draft",
    });
  });

  it("refuses with the status code when the error body is not a refusal document", async () => {
    vi.stubGlobal("fetch", answer({ detail: "Not Found" }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({ code: "404", detail: "" });
    vi.stubGlobal("fetch", answer({ ...REFUSAL, refusal: { reason: "nope" } }, false, 400));
    await expect(getStatus()).rejects.toMatchObject({ code: "400" });
  });

  it("refuses with the status code when the server says no with an empty body", async () => {
    vi.stubGlobal("fetch", emptyAnswer(401));
    await expect(getStatus()).rejects.toThrow("refused: 401");
  });

  it("refuses with 'no answer' when the request fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await expect(getStatus()).rejects.toMatchObject({ code: "no answer" });
  });

  it("refuses without calling the server when there is no token", async () => {
    const fetcher = answer({});
    vi.stubGlobal("fetch", fetcher);
    adoptToken(fakeWindow(""));
    await expect(getStatus()).rejects.toBeInstanceOf(Refusal);
    await expect(getStatus()).rejects.toMatchObject({ code: "no token" });
    expect(fetcher).not.toHaveBeenCalled();
  });
});
