import type { ChildProcess } from "node:child_process";
import { once } from "node:events";

// Both sit under vitest.e2e.config.ts's hookTimeout, so a launch that fails still reaches its close().
export const STOP_GRACE_MS = 10_000;
export const URL_WAIT_MS = 60_000;
const URL_PATTERN = /http:\/\/127\.0\.0\.1:\d+\/#token=\S+/;

function gone(server: ChildProcess): boolean {
  return server.exitCode !== null || server.signalCode !== null;
}

// A server that ignores SIGTERM is killed once the grace runs out, so no run leaves one behind.
export async function stop(server: ChildProcess | undefined, graceMs = STOP_GRACE_MS): Promise<void> {
  if (!server || gone(server)) return;
  const exited = once(server, "exit");
  server.kill("SIGTERM");
  let timer: NodeJS.Timeout | undefined;
  const late = new Promise<"late">((done) => {
    timer = setTimeout(() => done("late"), graceMs);
  });
  const first = await Promise.race([exited, late]);
  clearTimeout(timer);
  if (first === "late") {
    server.kill("SIGKILL");
    await exited;
  }
}

export function serverUrl(server: ChildProcess, waitMs = URL_WAIT_MS): Promise<string> {
  return new Promise<string>((found, fail) => {
    let seen = "";
    const timer = setTimeout(() => fail(new Error(`the server printed no URL in ${waitMs} ms`)), waitMs);
    server.stdout?.setEncoding("utf8");
    server.stdout?.on("data", (chunk: string) => {
      seen += chunk;
      const match = URL_PATTERN.exec(seen);
      if (match) {
        clearTimeout(timer);
        found(match[0]);
      }
    });
    server.on("exit", (code) => {
      clearTimeout(timer);
      fail(new Error(`the server exited (${code})`));
    });
  });
}
