import { test } from "node:test";
import assert from "node:assert/strict";
import { ChitraguptaWebapp } from "../../chitragupta/webapp/agent/opencode_plugin.js";

const SCOPE = "/scope/scope-1";
const SETTINGS = {
  python: "/usr/bin/python3",
  hook: "/pkg/chitragupta/webapp/agent/_opencode_hook.py",
  pythonpath: "/pkg",
  xdg: { XDG_CONFIG_HOME: "/person/config", XDG_DATA_HOME: "", XDG_STATE_HOME: "" },
};
const ENV = {
  CHITRAGUPTA_WRITE_SCOPE_FILE: SCOPE,
  OPENCODE_SERVER_PASSWORD: "secret",
  PATH: "/usr/bin",
};
const CALL = { tool: "bash", sessionID: "ses_1", callID: "call_1" };
const ARGS = { args: { command: "ls" } };

function deps({ env = ENV, settings = SETTINGS, read, write, answer } = {}) {
  const seen = { spawned: [], written: [] };
  return {
    seen,
    deps: {
      env,
      read: read ?? ((path) => {
        seen.read = path;
        return JSON.stringify(settings);
      }),
      write: write ?? ((path, text, options) => seen.written.push([path, text, options])),
      spawn: (program, argv, options) => {
        seen.spawned.push([program, argv, options]);
        return answer ?? { status: 0, stdout: '{"deny": false}\n', stderr: "" };
      },
    },
  };
}

async function hooks(options) {
  const made = deps(options);
  return { ...made, hooks: await ChitraguptaWebapp({}, made.deps) };
}

test("loading reads the settings beside the scope file and writes the ready file", async () => {
  const { seen } = await hooks();
  assert.equal(seen.read, `${SCOPE}.opencode-plugin.json`);
  assert.deepEqual(seen.written, [[`${SCOPE}.opencode-plugin.ready`, "", { mode: 0o600 }]]);
});

test("a known tool the hook passes runs, and the hook gets no password", async () => {
  const { hooks: h, seen } = await hooks();
  await h["tool.execute.before"](CALL, ARGS);
  const [[program, argv, options]] = seen.spawned;
  assert.equal(program, SETTINGS.python);
  assert.deepEqual(argv.slice(0, 2), ["-I", "-c"]);
  assert.match(argv[2], /sys\.path\.append\(sys\.argv\[1\]\)/);
  assert.deepEqual(argv.slice(3), ["/pkg", SETTINGS.hook]);
  assert.deepEqual(JSON.parse(options.input), { tool: "bash", args: { command: "ls" } });
  assert.equal(options.timeout, 10_000);
  assert.equal(options.env.OPENCODE_SERVER_PASSWORD, undefined);
  assert.equal(options.env.CHITRAGUPTA_WRITE_SCOPE_FILE, SCOPE);
  assert.equal(options.env.PATH, "/usr/bin");
});

test("a call with no arguments sends an empty object", async () => {
  const { hooks: h, seen } = await hooks();
  await h["tool.execute.before"]({ ...CALL, tool: "todowrite" }, {});
  assert.deepEqual(JSON.parse(seen.spawned[0][2].input), { tool: "todowrite", args: {} });
});

test("a deny throws the hook's message", async () => {
  const answer = { status: 0, stdout: '{"deny": true, "message": "Refused: no."}' };
  const { hooks: h } = await hooks({ answer });
  await assert.rejects(h["tool.execute.before"](CALL, ARGS), { message: "Refused: no." });
});

test("a deny with no message still throws", async () => {
  const { hooks: h } = await hooks({ answer: { status: 0, stdout: '{"deny": true}' } });
  await assert.rejects(h["tool.execute.before"](CALL, ARGS), /refused by its policy/);
});

for (const tool of ["task", "webfetch", "question", "multiedit", "fake_mcp_tool", undefined]) {
  test(`the tool ${tool} is refused without running the hook`, async () => {
    const { hooks: h, seen } = await hooks();
    await assert.rejects(h["tool.execute.before"]({ ...CALL, tool }, ARGS), /does not run the tool/);
    assert.deepEqual(seen.spawned, []);
  });
}

for (const [name, call] of [
  ["no call id", { ...CALL, callID: "" }],
  ["no session id", { ...CALL, sessionID: undefined }],
  ["an id that is not text", { ...CALL, callID: 7 }],
  ["no input", undefined],
]) {
  test(`a call with ${name} is refused`, async () => {
    const { hooks: h, seen } = await hooks();
    await assert.rejects(h["tool.execute.before"](call, ARGS), /no session or call id/);
    assert.deepEqual(seen.spawned, []);
  });
}

for (const [name, answer, pattern] of [
  ["a spawn error", { error: new Error("ENOENT"), status: null }, /policy hook failed\. Error: ENOENT/],
  ["a non-zero exit", { status: 2, stdout: "", stderr: "Traceback\n" }, /policy hook failed\. Traceback$/],
  ["a timeout", { error: new Error("spawnSync ETIMEDOUT"), status: null }, /ETIMEDOUT/],
  ["a kill with nothing said", { status: null, signal: "SIGKILL" }, /policy hook failed\.$/],
  ["bad JSON", { status: 0, stdout: "Traceback" }, /could not be read/],
  ["an answer with no verdict", { status: 0, stdout: '{"message": "x"}' }, /could not be read/],
  ["a verdict that is not a boolean", { status: 0, stdout: '{"deny": "no"}' }, /could not be read/],
  ["null", { status: 0, stdout: "null" }, /could not be read/],
]) {
  test(`${name} refuses the call`, async () => {
    const { hooks: h } = await hooks({ answer });
    await assert.rejects(h["tool.execute.before"](CALL, ARGS), pattern);
  });
}

for (const [name, options, pattern] of [
  ["a missing variable", { env: { PATH: "/usr/bin" } }, /scope variable is not set/],
  ["an empty variable", { env: { CHITRAGUPTA_WRITE_SCOPE_FILE: "" } }, /scope variable is not set/],
  [
    "missing settings",
    {
      read: () => {
        throw new Error("ENOENT");
      },
    },
    /settings could not be read/,
  ],
  ["settings that are not JSON", { read: () => "{" }, /settings could not be read/],
  ["settings with no hook", { settings: { ...SETTINGS, hook: "" } }, /not complete/],
  ["settings with no python", { settings: { ...SETTINGS, python: 3 } }, /not complete/],
  ["settings with no path", { settings: { ...SETTINGS, pythonpath: null } }, /not complete/],
  ["settings with no XDG values", { settings: { ...SETTINGS, xdg: null } }, /not complete/],
  ["settings with XDG text", { settings: { ...SETTINGS, xdg: "x" } }, /not complete/],
  ["an XDG value that is not text", { settings: { ...SETTINGS, xdg: { X: 1 } } }, /not complete/],
  ["null settings", { read: () => "null" }, /not complete/],
  [
    "a ready file that cannot be written",
    {
      write: () => {
        throw new Error("EACCES");
      },
    },
    /could not record that it loaded/,
  ],
]) {
  test(`${name} makes every call throw`, async () => {
    const { hooks: h, seen } = await hooks(options);
    await assert.rejects(h["tool.execute.before"](CALL, ARGS), pattern);
    assert.deepEqual(seen.spawned, []);
  });
}

test("the shell gets the scope variable, no password and the person's XDG values", async () => {
  const { hooks: h } = await hooks();
  const output = { env: { OPENCODE_SERVER_PASSWORD: "x" } };
  await h["shell.env"]({ cwd: "/project" }, output);
  assert.deepEqual(output.env, {
    OPENCODE_SERVER_PASSWORD: "",
    CHITRAGUPTA_WRITE_SCOPE_FILE: SCOPE,
    XDG_CONFIG_HOME: "/person/config",
    XDG_DATA_HOME: "",
    XDG_STATE_HOME: "",
  });
});

test("a shell with no environment yet still gets the password emptied", async () => {
  const { hooks: h } = await hooks({ env: {} });
  const output = {};
  await h["shell.env"]({}, output);
  assert.deepEqual(output.env, { OPENCODE_SERVER_PASSWORD: "" });
});

test("with settings unread the shell keeps the scope variable and empties the password", async () => {
  const { hooks: h } = await hooks({ read: () => "{" });
  const output = { env: {} };
  await h["shell.env"]({}, output);
  assert.deepEqual(output.env, { OPENCODE_SERVER_PASSWORD: "", CHITRAGUPTA_WRITE_SCOPE_FILE: SCOPE });
});

test("the plugin file exports exactly one plugin", async () => {
  const module = await import("../../chitragupta/webapp/agent/opencode_plugin.js");
  assert.deepEqual(Object.keys(module), ["ChitraguptaWebapp"]);
});

test("with no injected parts it reads the real process, and refuses without the variable", async () => {
  const saved = process.env.CHITRAGUPTA_WRITE_SCOPE_FILE;
  delete process.env.CHITRAGUPTA_WRITE_SCOPE_FILE;
  try {
    const h = await ChitraguptaWebapp({});
    await assert.rejects(h["tool.execute.before"](CALL, ARGS), /scope variable is not set/);
  } finally {
    if (saved !== undefined) process.env.CHITRAGUPTA_WRITE_SCOPE_FILE = saved;
  }
});
