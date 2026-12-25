import { flushPromises } from "@vue/test-utils";
import { vi } from "vitest";

import { adoptToken } from "@/api/client";
import { useAgentStore } from "@/stores/agent";

import { sse } from "./helpers";

export const SESSION = { kind: "session", seq: 1, agent: null, session_id: null, harness: "claude", scope: "read", state: "idle", resumed: false, resume: null, binding: null, background: false };

export interface Live {
  push(event: object): void;
  end(): void;
  fail(): void;
}

function live(): { body: ReadableStream<Uint8Array>; stream: Live } {
  const encoder = new TextEncoder();
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  return {
    body,
    stream: {
      push: (event) => controller.enqueue(encoder.encode(sse(event as { kind: string; seq: number }))),
      end: () => controller.close(),
      fail: () => controller.error(new TypeError("network")),
    },
  };
}

type Answer = { status: number; body?: unknown };

export function server() {
  const streams: Live[] = [];
  const bodies: Record<string, unknown[]> = {};
  const answers: Record<string, Answer[]> = {};
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const sent = JSON.parse(String(init.body));
    (bodies[path] ??= []).push(sent);
    const planned = answers[path]?.shift();
    if (planned && planned.status >= 300) {
      return { ok: false, status: planned.status, json: () => Promise.resolve(planned.body ?? null) };
    }
    if (path === "/api/agent/session") {
      const { body, stream } = live();
      streams.push(stream);
      init.signal?.addEventListener("abort", () => stream.fail());
      return { ok: true, status: 200, body };
    }
    return { ok: true, status: planned?.status ?? 202, json: () => Promise.resolve(planned?.body ?? { turn: 1 }) };
  });
  vi.stubGlobal("fetch", fetcher);
  return {
    fetcher,
    bodies,
    streams,
    latest: () => streams.at(-1) as Live,
    plan: (path: string, ...planned: Answer[]) => void (answers[path] = planned),
  };
}

export async function settle() {
  for (let round = 0; round < 5; round += 1) await flushPromises();
}

export function withToken() {
  adoptToken({
    location: { hash: "#token=abc", pathname: "/" },
    history: { replaceState: vi.fn() },
    sessionStorage: { getItem: () => null, setItem: () => undefined },
  } as unknown as Window);
}

export async function attached() {
  const fake = server();
  const agent = useAgentStore();
  await agent.attach();
  fake.latest().push(SESSION);
  await settle();
  return { fake, agent };
}
