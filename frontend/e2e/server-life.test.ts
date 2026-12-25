import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";

import { afterEach, describe, expect, it } from "vitest";

import { serverUrl, stop } from "./server-life";

const children: ChildProcess[] = [];

function child(script: string): ChildProcess {
  const started = spawn(process.execPath, ["-e", script], { stdio: ["ignore", "pipe", "inherit"] });
  children.push(started);
  return started;
}

async function up(started: ChildProcess): Promise<void> {
  await once(started.stdout!, "data");
}

afterEach(() => {
  for (const started of children.splice(0)) if (started.exitCode === null && started.signalCode === null) started.kill("SIGKILL");
});

describe("stop", () => {
  it("ends a server that obeys SIGTERM with SIGTERM", async () => {
    const server = child("setInterval(() => {}, 1000); console.log('up')");
    await up(server);
    await stop(server, 5_000);
    expect(server.signalCode).toBe("SIGTERM");
  });

  it("kills a server that ignores SIGTERM once the grace runs out", async () => {
    const server = child("process.on('SIGTERM', () => {}); setInterval(() => {}, 1000); console.log('up')");
    await up(server);
    await stop(server, 50);
    expect(server.signalCode).toBe("SIGKILL");
  });

  it("returns at once for a server that has already gone", async () => {
    const server = child("console.log('up')");
    await once(server, "exit");
    await stop(server, 5_000);
    await stop(undefined);
    expect(server.exitCode).toBe(0);
  });
});

describe("serverUrl", () => {
  it("is the URL the server prints", async () => {
    const server = child("console.log('serving http://127.0.0.1:5173/#token=abc'); setInterval(() => {}, 1000)");
    await expect(serverUrl(server, 5_000)).resolves.toBe("http://127.0.0.1:5173/#token=abc");
  });

  it("rejects when the server prints no URL in time", async () => {
    const server = child("console.log('starting'); setInterval(() => {}, 1000)");
    await expect(serverUrl(server, 50)).rejects.toThrow("the server printed no URL in 50 ms");
  });

  it("rejects when the server exits first", async () => {
    const server = child("process.exit(3)");
    await expect(serverUrl(server, 5_000)).rejects.toThrow("the server exited (3)");
  });
});
