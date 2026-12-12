import { test } from "node:test";
import assert from "node:assert/strict";
import { ChitraguptaTokens } from "../../.opencode/plugins/chitragupta-tokens.js";

async function fire(event, answer = () => ({})) {
  const calls = [];
  const run = (script, payload, spawn, resolve, timeout) => {
    calls.push([script, payload, spawn, resolve, timeout]);
    return answer();
  };
  const hooks = await ChitraguptaTokens({}, run);
  const result = await hooks.event({ event });
  return { calls, result };
}

test("an idle session runs the token hook with its id", async () => {
  const { calls, result } = await fire({ type: "session.idle", properties: { sessionID: "ses1" } });
  assert.deepEqual(calls, [
    ["token_hook.py", { harness: "opencode", session_id: "ses1" }, undefined, undefined, 10_000],
  ]);
  assert.equal(result, undefined);
});

test("other events run nothing", async () => {
  for (const event of [
    { type: "message.updated", properties: { sessionID: "ses1" } },
    { type: "session.idle", properties: {} },
    { type: "session.idle" },
    undefined,
  ]) {
    assert.deepEqual((await fire(event)).calls, []);
  }
});

test("whatever the hook returns or throws is ignored", async () => {
  const idle = { type: "session.idle", properties: { sessionID: "ses1" } };
  assert.equal((await fire(idle, () => ({ failed: true, detail: "x" }))).result, undefined);
  const thrown = await fire(idle, () => {
    throw new Error("boom");
  });
  assert.equal(thrown.result, undefined);
  assert.equal(thrown.calls.length, 1);
});
