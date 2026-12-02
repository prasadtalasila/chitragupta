import type { StatusPayload } from "@/api/generated/api/status";
import validateStatus from "@/api/generated/api/status.validate.js";
import validateRefusal from "@/api/generated/refusal.validate.js";
import { readItem, storageOf, writeItem } from "@/lib/storage";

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
