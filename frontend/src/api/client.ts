import type { StatusPayload } from "@/api/generated/api/status";
import validateStatus from "@/api/generated/api/status.validate.js";
import type { RouteRefusalBody } from "@/api/generated/api/refusal";
import validateRouteRefusal from "@/api/generated/api/refusal.validate.js";
import validateRefusal from "@/api/generated/refusal.validate.js";
import { type SseMessage, SseParser } from "@/lib/sse";
import { readItem, storageOf, writeItem } from "@/lib/storage";

export const STORAGE_KEY = "chitragupta.token";

export type Validator<T> = ((doc: unknown) => doc is T) & {
  errors?: readonly { instancePath: string }[] | null;
};

export class Refusal extends Error {
  constructor(
    readonly code: string,
    readonly detail = "",
    // The core's own refusal, when the body is one: enveloped, or a route's bare one.
    readonly refusal: RouteRefusalBody | null = null,
    // The request was a POST: what failed was asked to do something, and was no load.
    readonly posted = false,
  ) {
    super(detail ? `refused: ${code}: ${detail}` : `refused: ${code}`);
  }
}

// Every reason the server gives a conflict; tests/webapp/test_conflict_reasons.py holds this list to the server's.
const CONFLICTS: readonly RouteRefusalBody["reason"][] = ["conflict", "busy", "queue_full", "stopped", "changed"];

export function isConflict(error: unknown): boolean {
  return error instanceof Refusal && error.refusal !== null && CONFLICTS.includes(error.refusal.reason);
}

let token: string | null = null;

// The token arrives in the URL fragment, which no server receives, and is
// kept in sessionStorage, never in a cookie: every port on 127.0.0.1 would
// receive a cookie.
export function takeToken(win: Window): string | null {
  const storage = storageOf(win, "sessionStorage");
  const fromUrl = new URLSearchParams(win.location.hash.replace(/^#/, "")).get("token");
  if (fromUrl === null) return readItem(storage, STORAGE_KEY) || null;
  win.history.replaceState(null, "", win.location.pathname);
  if (!fromUrl) return null;
  writeItem(storage, STORAGE_KEY, fromUrl);
  return fromUrl;
}

export function adoptToken(win: Window): void {
  token = takeToken(win);
}

function entryOf(entry: unknown): string {
  const { loc, msg } = (entry ?? {}) as { loc?: unknown; msg?: unknown };
  if (typeof msg !== "string") return "";
  // An item of a list field ends its `loc` with an index; the field is the last name.
  const field = Array.isArray(loc) ? loc.findLast((part) => typeof part === "string") : undefined;
  return field === undefined ? msg : `${String(field)}: ${msg}`;
}

// FastAPI's own 422 lists its errors; WA-1's routes send one sentence.
function detailOf(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (Array.isArray(detail)) return detail.map(entryOf).filter(Boolean).join("; ");
  return typeof detail === "string" ? detail : "";
}

async function refusalOf(response: Response, posted: boolean): Promise<Refusal> {
  const body: unknown = await response.json().catch(() => null);
  if (validateRefusal(body) || validateRouteRefusal(body)) {
    return new Refusal(body.refusal.reason, body.refusal.message, body.refusal, posted);
  }
  return new Refusal(String(response.status), detailOf(body), null, posted);
}

export function firstErrorPath(validate: Validator<unknown>): string {
  return validate.errors?.[0]?.instancePath || "/";
}

// The only fetch in the app; nothing reaches a caller unvalidated.
async function send(path: string, init: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, { ...init, cache: "no-store" });
  } catch {
    throw new Refusal("no answer");
  }
  if (!response.ok) throw await refusalOf(response, init.method === "POST");
  return response;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  if (!token) throw new Refusal("no token");
  return send(path, { ...init, headers: { Authorization: `Bearer ${token}`, ...init.headers } });
}

async function validated<T>(response: Response, validate: Validator<T>, posted = false): Promise<T> {
  const body: unknown = await response.json().catch(() => undefined);
  if (!validate(body)) throw new Refusal("shape", firstErrorPath(validate), null, posted);
  return body;
}

function posting(body: unknown): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

export async function getPayload<T>(path: string, validate: Validator<T>): Promise<T> {
  return validated(await request(path), validate);
}

// A file the build wrote beside the page: the static mount asks for no token, so none is sent.
export async function getAsset<T>(path: string, validate: Validator<T>): Promise<T> {
  return validated(await send(path, {}), validate);
}

// Text, not JSON: only the Help sheet's build-checked fragments are read this way.
export async function getAssetText(path: string): Promise<string> {
  return (await send(path, {})).text();
}

// A file a write produced: fetched with the token, since the static mount would hand it to anyone.
export async function getBlob(path: string): Promise<Blob> {
  return (await request(path)).blob();
}

export async function postJson<T>(path: string, body: unknown, validate?: Validator<T>): Promise<T | undefined> {
  const response = await request(path, posting(body));
  return validate ? validated(response, validate, true) : undefined;
}

// The file itself goes to fetch, never its bytes: it may be hundreds of megabytes.
export async function postFile<T>(path: string, file: Blob, validate: Validator<T>, signal: AbortSignal): Promise<T> {
  return validated(await request(path, { method: "POST", headers: { "Content-Type": "application/gzip" }, body: file, signal }), validate, true);
}

export type StreamReader = (onMessage: (message: SseMessage) => void) => Promise<void>;

// Server-sent events over fetch, never EventSource, which cannot send the bearer header. No body is a GET.
export async function openStream(path: string, body: unknown, signal: AbortSignal): Promise<StreamReader> {
  const response = await request(path, { ...(body === undefined ? {} : posting(body)), signal });
  if (!response.body) throw new Refusal("no answer");
  const reader = response.body.getReader();
  return async (onMessage) => {
    const decoder = new TextDecoder();
    const parser = new SseParser();
    try {
      for (let chunk = await reader.read(); !chunk.done; chunk = await reader.read()) {
        parser.push(decoder.decode(chunk.value, { stream: true })).forEach(onMessage);
      }
      [...parser.push(decoder.decode()), ...parser.end()].forEach(onMessage);
    } catch (error) {
      // A reader left open keeps the connection, and the server counts the tab as attached.
      await reader.cancel().catch(() => undefined);
      throw error;
    }
  };
}

export function getStatus(): Promise<StatusPayload> {
  return getPayload("/api/status", validateStatus);
}
