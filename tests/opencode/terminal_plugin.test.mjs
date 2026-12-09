import { test } from "node:test";
import assert from "node:assert/strict";
import { ChitraguptaPolicy } from "../../chitragupta/core/terminal_plugin.js";

const ARGV = ["/usr/bin/python3", "-I", "-m", "chitragupta.terminal_hook", "opencode", "--root", "/project"];
const CALL = { tool: "bash" };
const ARGS = { args: { command: "ls" } };

function build({ policy = { argv: ARGV }, read, answer } = {}) {
  const seen = { spawned: [] };
  return {
    seen,
    deps: {
      env: { PATH: "/usr/bin" },
      policy: "/p/policy.json",
      read: read ?? ((path) => {
        seen.read = path;
        return JSON.stringify(policy);
      }),
      spawn: (program, argv, options) => {
        seen.spawned.push([program, argv, options]);
        return answer ?? { status: 0, stdout: '{"deny": false}\n', stderr: "" };
      },
    },
  };
}

async function hooks(options, context = { directory: "/project/content" }) {
  const made = build(options);
  return { ...made, hooks: await ChitraguptaPolicy(context, made.deps) };
}

test("a call the hook passes runs, with the argv spawned and no shell", async () => {
  const { hooks: h, seen } = await hooks();
  await h["tool.execute.before"](CALL, ARGS);
  const [[program, argv, options]] = seen.spawned;
  assert.equal(seen.read, "/p/policy.json");
  assert.equal(program, ARGV[0]);
  assert.deepEqual(argv, ARGV.slice(1));
  assert.deepEqual(JSON.parse(options.input), {
    tool: "bash",
    args: { command: "ls" },
    cwd: "/project/content",
    call: null,
    session: null,
  });
  assert.equal(options.cwd, "/project/content");
  assert.equal(options.timeout, 10_000);
  assert.equal(options.shell, undefined);
});

test("a call sends OpenCode's call and session ids for the security log", async () => {
  const { hooks: h, seen } = await hooks();
  await h["tool.execute.before"]({ ...CALL, callID: "c1", sessionID: "s2" }, ARGS);
  const sent = JSON.parse(seen.spawned[0][2].input);
  assert.deepEqual([sent.call, sent.session], ["c1", "s2"]);
});

test("a call with no arguments sends an empty object", async () => {
  const { hooks: h, seen } = await hooks();
  await h["tool.execute.before"](CALL, undefined);
  assert.deepEqual(JSON.parse(seen.spawned[0][2].input).args, {});
});

for (const [name, context] of [
  ["no context", null],
  ["no directory", {}],
  ["an empty directory", { directory: "" }],
]) {
  test(`a plugin with ${name} sends its own working directory`, async () => {
    const { hooks: h, seen } = await hooks({}, context);
    await h["tool.execute.before"](CALL, ARGS);
    const [[, , options]] = seen.spawned;
    assert.equal(JSON.parse(options.input).cwd, process.cwd());
    assert.equal(options.cwd, process.cwd());
  });
}

test("a deny throws the hook's message", async () => {
  const answer = { status: 0, stdout: '{"deny": true, "message": "Refused: no."}' };
  const { hooks: h } = await hooks({ answer });
  await assert.rejects(h["tool.execute.before"](CALL, ARGS), { message: "Refused: no." });
});

test("a deny with no message still throws", async () => {
  const { hooks: h } = await hooks({ answer: { status: 0, stdout: '{"deny": true}' } });
  await assert.rejects(h["tool.execute.before"](CALL, ARGS), /refused by its policy/);
});

for (const [name, call] of [
  ["no tool", {}],
  ["an empty tool", { tool: "" }],
  ["no input", undefined],
]) {
  test(`a call with ${name} is refused without running the hook`, async () => {
    const { hooks: h, seen } = await hooks();
    await assert.rejects(h["tool.execute.before"](call, ARGS), /names no tool/);
    assert.deepEqual(seen.spawned, []);
  });
}

for (const [name, answer, pattern] of [
  ["a spawn error", { error: new Error("ENOENT"), status: null }, /chitragupta doctor.*Error: ENOENT/],
  ["a non-zero exit", { status: 2, stdout: "", stderr: "Traceback\n" }, /chitragupta doctor.*Traceback$/],
  ["a timeout", { error: new Error("spawnSync ETIMEDOUT"), status: null }, /ETIMEDOUT/],
  ["a kill with nothing said", { status: null, signal: "SIGKILL" }, /doctor`\.$/],
  ["bad JSON", { status: 0, stdout: "Traceback" }, /could not be read/],
  ["no verdict", { status: 0, stdout: '{"message": "x"}' }, /could not be read/],
  ["a verdict that is not a boolean", { status: 0, stdout: '{"deny": "no"}' }, /could not be read/],
  ["null", { status: 0, stdout: "null" }, /could not be read/],
]) {
  test(`${name} refuses the call`, async () => {
    const { hooks: h } = await hooks({ answer });
    await assert.rejects(h["tool.execute.before"](CALL, ARGS), pattern);
  });
}

for (const [name, options, pattern] of [
  [
    "a missing policy.json",
    {
      read: () => {
        throw new Error("ENOENT");
      },
    },
    /could not be read.*chitragupta doctor/,
  ],
  ["a policy.json that is not JSON", { read: () => "{" }, /could not be read/],
  ["null", { read: () => "null" }, /no usable command/],
  ["no argv", { policy: {} }, /no usable command/],
  ["an argv that is not a list", { policy: { argv: "python" } }, /no usable command/],
  ["an empty argv", { policy: { argv: [] } }, /no usable command/],
  ["an argv with an empty string", { policy: { argv: ["python", ""] } }, /no usable command/],
  ["an argv with a non-string", { policy: { argv: ["python", 3] } }, /no usable command/],
]) {
  test(`${name} makes every call throw`, async () => {
    const { hooks: h, seen } = await hooks(options);
    await assert.rejects(h["tool.execute.before"](CALL, ARGS), pattern);
    assert.deepEqual(seen.spawned, []);
  });
}

test("the plugin file exports exactly one plugin", async () => {
  const module = await import("../../chitragupta/core/terminal_plugin.js");
  assert.deepEqual(Object.keys(module), ["ChitraguptaPolicy"]);
});

test("with no injected parts it reads the real policy path and refuses", async () => {
  const h = await ChitraguptaPolicy({});
  await assert.rejects(h["tool.execute.before"](CALL, ARGS), /chitragupta doctor/);
});
