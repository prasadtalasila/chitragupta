import type { StatusPayload } from "@/api/generated/api/status";
import validateStatus from "@/api/generated/api/status.validate.js";
import validateRefusal from "@/api/generated/refusal.validate.js";

export const STORAGE_KEY = "chitragupta.token";

export type Validator<T> = ((doc: unknown) => doc is T) & {
  errors?: readonly { instancePath: string }[] | null;
};

export class Refusal extends Error {
  constructor(
    readonly code: string,
    readonly detail = "",
  ) {
    super(detail ? `refused: ${code}: ${detail}` : `refused: ${code}`);
  }
}

let token: string | null = null;

function storageOf(win: Window): Storage | null {
  try {
    return win.sessionStorage;
  } catch {
    return null;
  }
}

function remember(storage: Storage | null, value: string): void {
  try {
    storage?.setItem(STORAGE_KEY, value);
  } catch {
    return;
  }
}

function recall(storage: Storage | null): string | null {
  try {
    return storage?.getItem(STORAGE_KEY) || null;
  } catch {
    return null;
  }
}

// The token arrives in the URL fragment, which no server receives, and is
// kept in sessionStorage, never in a cookie: every port on 127.0.0.1 would
// receive a cookie.
export function takeToken(win: Window): string | null {
  const storage = storageOf(win);
  const fromUrl = new URLSearchParams(win.location.hash.replace(/^#/, "")).get("token");
  if (fromUrl === null) return recall(storage);
  win.history.replaceState(null, "", win.location.pathname);
  if (!fromUrl) return null;
  remember(storage, fromUrl);
  return fromUrl;
}

export function adoptToken(win: Window): void {
  token = takeToken(win);
}

async function refusalOf(response: Response): Promise<Refusal> {
  const body: unknown = await response.json().catch(() => null);
  if (validateRefusal(body)) return new Refusal(body.refusal.reason, body.refusal.message);
  return new Refusal(String(response.status));
}

function firstErrorPath(validate: Validator<unknown>): string {
  return validate.errors?.[0]?.instancePath || "/";
}

// The only fetch in the app; nothing reaches a caller unvalidated.
export async function getPayload<T>(path: string, validate: Validator<T>): Promise<T> {
  if (!token) throw new Refusal("no token");
  let response: Response;
  try {
    response = await fetch(path, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    throw new Refusal("no answer");
  }
  if (!response.ok) throw await refusalOf(response);
  const body: unknown = await response.json().catch(() => undefined);
  if (!validate(body)) throw new Refusal("shape", firstErrorPath(validate));
  return body;
}

export function getStatus(): Promise<StatusPayload> {
  return getPayload("/api/status", validateStatus);
}
