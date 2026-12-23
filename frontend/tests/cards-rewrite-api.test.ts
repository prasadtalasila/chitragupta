import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { NO_CHOICE } from "@/agent/modelChoice";
import * as client from "@/api/client";
import { forgetRewrites, refineRewrite, rewriteState } from "@/api/rewrite";

import { answer } from "./corpus-data";
import { event, ID } from "./rewrite-cards-data";

const last = () => {
  const [path, init] = vi.mocked(fetch).mock.lastCall!;
  return [path, JSON.parse(init!.body as string)];
};

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});
afterEach(() => vi.unstubAllGlobals());

it("refines a thread with the person's words or none, and the model only when chosen", async () => {
  vi.stubGlobal("fetch", vi.fn(() => answer({ id: ID }, 202)));
  expect(await refineRewrite("tab", ID, "shorter", { model: "m", effort: "high" })).toEqual({ id: ID });
  expect(last()).toEqual(["/api/agent/rewrite/refine", { tab: "tab", id: ID, words: "shorter", model: "m", effort: "high" }]);
  await refineRewrite("tab", ID, null, NO_CHOICE);
  expect(last()[1]).toEqual({ tab: "tab", id: ID, words: null });
});

it("asks for the threads still held, and lets some go", async () => {
  const { seq, ...thread } = event();
  expect(seq).toBe(1);
  vi.stubGlobal("fetch", vi.fn(() => answer({ threads: [thread] })));
  expect(await rewriteState("tab", [ID])).toEqual([thread]);
  expect(last()).toEqual(["/api/agent/rewrite/state", { tab: "tab", ids: [ID] }]);
  await forgetRewrites("tab", [ID]);
  expect(last()).toEqual(["/api/agent/rewrite/forget", { tab: "tab", ids: [ID] }]);
});
