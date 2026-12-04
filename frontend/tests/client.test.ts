import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  adoptToken,
  getPayload,
  getStatus,
  openStream,
  postJson,
  Refusal,
  STORAGE_KEY,
  takeToken,
  type Validator,
} from "@/api/client";
import type { SseMessage } from "@/lib/sse";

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
    const fetcher = answer({ project: "p", version: "1", min_passage_chars: 60 });
    vi.stubGlobal("fetch", fetcher);
    await expect(getStatus()).resolves.toEqual({ project: "p", version: "1", min_passage_chars: 60 });
    expect(fetcher).toHaveBeenCalledWith("/api/status", {
      headers: { Authorization: "Bearer abc" },
      cache: "no-store",
    });
  });

  it("refuses a body with a wrong type, naming the path of the first error", async () => {
    vi.stubGlobal("fetch", answer({ project: 7, version: "1", min_passage_chars: 60 }));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/project" });
  });

  it("refuses a body with a missing or an extra key at the root", async () => {
    vi.stubGlobal("fetch", answer({ project: "p" }));
    await expect(getStatus()).rejects.toMatchObject({ code: "shape", detail: "/" });
    vi.stubGlobal("fetch", answer({ project: "p", version: "1", min_passage_chars: 60, extra: true }));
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
      refusal: REFUSAL.refusal,
    });
  });

  it("refuses with the reason and message of a route's bare refusal", async () => {
    vi.stubGlobal("fetch", answer({ refusal: REFUSAL.refusal }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({
      code: "not_found",
      detail: "missing.md: no such draft",
      refusal: REFUSAL.refusal,
    });
  });

  it("reads no refusal from a bare refusal with a key it does not name", async () => {
    vi.stubGlobal("fetch", answer({ refusal: REFUSAL.refusal, extra: 1 }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({ code: "404", refusal: null });
  });

  it("refuses with the status code when the error body is not a refusal document", async () => {
    vi.stubGlobal("fetch", answer({ detail: "Not Found" }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({ code: "404", detail: "Not Found", refusal: null });
    vi.stubGlobal("fetch", answer({ detail: 3 }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({ code: "404", detail: "" });
    vi.stubGlobal("fetch", answer({ detail: [null, 7, { msg: 3 }] }, false, 404));
    await expect(getStatus()).rejects.toMatchObject({ code: "404", detail: "" });
    vi.stubGlobal("fetch", answer({ ...REFUSAL, refusal: { reason: "nope" } }, false, 400));
    await expect(getStatus()).rejects.toMatchObject({ code: "400" });
  });

  it("reads FastAPI's list detail as each entry's field and message", async () => {
    const detail = [
      { type: "int_parsing", loc: ["query", "k"], msg: "Input should be a valid integer" },
      { type: "missing", loc: ["query", "draft"], msg: "Field required" },
      { type: "value_error", msg: "Value error, too long" },
    ];
    vi.stubGlobal("fetch", answer({ detail }, false, 422));
    await expect(getStatus()).rejects.toMatchObject({
      code: "422",
      detail: "k: Input should be a valid integer; draft: Field required; Value error, too long",
    });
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

function streamOf(chunks: string[], failAfter = false) {
  const encoder = new TextEncoder();
  const left = [...chunks];
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      const chunk = left.shift();
      if (chunk !== undefined) controller.enqueue(encoder.encode(chunk));
      else if (failAfter) controller.error(new TypeError("network"));
      else controller.close();
    },
  });
}

describe("postJson", () => {
  beforeEach(() => {
    adoptToken(fakeWindow("#token=abc"));
  });

  it("posts JSON with the bearer header and returns the validated body", async () => {
    const fetcher = answer({ turn: 2 });
    vi.stubGlobal("fetch", fetcher);
    const validate = ((doc: unknown) => typeof doc === "object") as Validator<{ turn: number }>;
    await expect(postJson("/api/agent/prompt", { tab: "t", text: "hi" }, validate)).resolves.toEqual({ turn: 2 });
    expect(fetcher).toHaveBeenCalledWith("/api/agent/prompt", {
      method: "POST",
      headers: { Authorization: "Bearer abc", "Content-Type": "application/json" },
      body: '{"tab":"t","text":"hi"}',
      cache: "no-store",
    });
  });

  it("reads no body when given no validator", async () => {
    const json = vi.fn();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 202, json }));
    await expect(postJson("/api/agent/new", { tab: "t" })).resolves.toBeUndefined();
    expect(json).not.toHaveBeenCalled();
  });

  it("refuses a body that does not match, and a route's detail", async () => {
    vi.stubGlobal("fetch", answer({ turn: "x" }));
    const validate = (() => false) as unknown as Validator<never>;
    await expect(postJson("/p", {}, validate)).rejects.toMatchObject({ code: "shape" });
    vi.stubGlobal("fetch", answer({ detail: "a turn is running" }, false, 409));
    await expect(postJson("/p", {})).rejects.toMatchObject({ code: "409", detail: "a turn is running" });
  });
});

describe("openStream", () => {
  beforeEach(() => {
    adoptToken(fakeWindow("#token=abc"));
  });

  it("posts the body, then hands on each message as it arrives, the last unterminated one included", async () => {
    const fetcher = vi.fn().mockResolvedValue({ ok: true, status: 200, body: streamOf(["id: 1\nda", "ta: a\n\n", "data: b"]) });
    vi.stubGlobal("fetch", fetcher);
    const signal = new AbortController().signal;
    const read = await openStream("/api/agent/session", { tab: "t" }, signal);
    expect(fetcher).toHaveBeenCalledWith("/api/agent/session", {
      method: "POST",
      headers: { Authorization: "Bearer abc", "Content-Type": "application/json" },
      body: '{"tab":"t"}',
      cache: "no-store",
      signal,
    });
    const seen: SseMessage[] = [];
    await read((message) => seen.push(message));
    expect(seen).toEqual([
      { id: "1", event: "message", data: "a" },
      { id: null, event: "message", data: "b" },
    ]);
  });

  it("refuses before reading when the server says no", async () => {
    vi.stubGlobal("fetch", answer({ detail: "the server is stopping" }, false, 503));
    await expect(openStream("/s", {}, new AbortController().signal)).rejects.toMatchObject({ code: "503" });
  });

  it("refuses a stream with no body as no answer", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, body: null }));
    await expect(openStream("/s", {}, new AbortController().signal)).rejects.toMatchObject({ code: "no answer" });
  });

  it("rejects when the stream breaks, after handing on what came before", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, body: streamOf(["data: a\n\n"], true) }));
    const read = await openStream("/s", {}, new AbortController().signal);
    const seen: SseMessage[] = [];
    await expect(read((message) => seen.push(message))).rejects.toThrow("network");
    expect(seen).toHaveLength(1);
  });
});
