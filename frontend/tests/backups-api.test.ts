import { beforeEach, describe, expect, it, vi } from "vitest";

import { listBackups, uploadBackup } from "@/api/backups";
import { adoptToken, Refusal } from "@/api/client";
import limit from "@/api/generated/webapp/upload-limit.json";

import { answer } from "./corpus-data";
import { backups } from "./backups-dom";

const SENT = new File(["x"], "a & b.tar.gz");

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

function serve(body: unknown, status = 200) {
  const fetcher = vi.fn<(path: string, init: RequestInit) => Promise<unknown>>(() => answer(body, status));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

describe("the backups' reads and the upload", () => {
  it("lists every backup, or one draft's", async () => {
    const fetcher = serve(backups());
    expect(await listBackups()).toEqual(backups());
    await listBackups("content/drafts/a.md");
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/draft/dossier/backups", "/api/draft/dossier/backups?draft=content%2Fdrafts%2Fa.md"]);
  });

  it("hands the file itself to fetch, with the token, its name and the draft", async () => {
    const fetcher = serve({ archive: "drafts-a-b.tar.gz", said: "Kept." });
    const { signal } = new AbortController();
    expect(await uploadBackup(SENT, signal, "content/drafts/a.md")).toEqual({ archive: "drafts-a-b.tar.gz", said: "Kept." });
    const [path, init] = fetcher.mock.calls[0]!;
    expect(path).toBe("/api/draft/dossier/backups/upload?name=a+%26+b.tar.gz&draft=content%2Fdrafts%2Fa.md");
    expect(init).toMatchObject({ method: "POST", headers: { Authorization: "Bearer t" } });
    expect([init.body, init.signal]).toEqual([SENT, signal]);
    await uploadBackup(SENT, signal);
    expect(fetcher.mock.calls[1]![0]).toBe("/api/draft/dossier/backups/upload?name=a+%26+b.tar.gz");
  });

  it("refuses an answer that names no file", async () => {
    serve({});
    await expect(uploadBackup(SENT, new AbortController().signal)).rejects.toEqual(new Refusal("shape", "/", null, true));
  });

  it("holds the server's own limit and words", () => {
    expect(limit.bytes).toBe(200 * 1024 * 1024);
    expect(limit.said).toContain("larger than 200 MB");
  });
});
