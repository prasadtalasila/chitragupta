// The chitragupta webapp's OpenCode plugin, copied into the webapp's own
// OpenCode home. Its tool.execute.before runs the Python policy hook on
// every call and throws on a deny, so a call the approval channel never
// sees is still refused; it fails closed. Its shell.env keeps the server's
// password and home out of the agent's shell. This file exports one plugin
// only: OpenCode loads every export of a plugin file as a plugin.
import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";

const VARIABLE = "CHITRAGUPTA_WRITE_SCOPE_FILE";
const PASSWORD = "OPENCODE_SERVER_PASSWORD";
const SETTINGS_SUFFIX = ".opencode-plugin.json";
const READY_SUFFIX = ".opencode-plugin.ready";
const HOOK_TIMEOUT_MS = 10_000;
// `task` is not here: the webapp runs no OpenCode subagent.
const KNOWN = new Set([
  "bash",
  "read",
  "glob",
  "grep",
  "edit",
  "write",
  "apply_patch",
  "skill",
  "todowrite",
  "invalid",
]);
const PREFIX = "chitragupta webapp: refused";

const isText = (value) => typeof value === "string" && value !== "";

function validSettings(settings) {
  const xdg = settings?.xdg;
  return (
    isText(settings?.python) &&
    isText(settings?.hook) &&
    isText(settings?.pythonpath) &&
    xdg !== null &&
    typeof xdg === "object" &&
    Object.values(xdg).every((value) => typeof value === "string")
  );
}

function load(env, read, write) {
  const scope = env[VARIABLE];
  if (!isText(scope)) return { problem: "the scope variable is not set" };
  let settings;
  try {
    settings = JSON.parse(read(scope + SETTINGS_SUFFIX, "utf8"));
  } catch {
    return { scope, problem: "its settings could not be read" };
  }
  if (!validSettings(settings)) return { scope, problem: "its settings are not complete" };
  try {
    write(scope + READY_SUFFIX, "", { mode: 0o600 });
  } catch {
    return { scope, problem: "it could not record that it loaded" };
  }
  return { scope, settings };
}

// `-I` ignores PYTHONPATH and every PYTHON* variable and keeps the hook's
// and the working directories off sys.path; the package's directory is
// appended after the standard library, so no file there can shadow it.
const BOOT = "import runpy, sys; sys.path.append(sys.argv[1]); runpy.run_path(sys.argv[2], run_name='__main__')";

function hookAnswer(state, tool, args, env, spawn) {
  const child = { ...env, [VARIABLE]: state.scope };
  delete child[PASSWORD];
  const argv = ["-I", "-c", BOOT, state.settings.pythonpath, state.settings.hook];
  const result = spawn(state.settings.python, argv, {
    input: JSON.stringify({ tool, args: args ?? {} }),
    encoding: "utf8",
    timeout: HOOK_TIMEOUT_MS,
    env: child,
  });
  if (result.error || result.status !== 0) {
    const detail = String(result.error ?? result.stderr ?? "").trim();
    throw new Error(`${PREFIX}: its policy hook failed. ${detail}`.trim());
  }
  try {
    const answer = JSON.parse(result.stdout);
    if (typeof answer?.deny === "boolean") return answer;
  } catch {
    // read as unreadable below
  }
  throw new Error(`${PREFIX}: its policy hook's answer could not be read.`);
}

// As the server's tripwire does, a call with no id is never judged.
function before(state, input, output, env, spawn) {
  if (state.problem) throw new Error(`${PREFIX}: the webapp's plugin is not set up (${state.problem}).`);
  if (!isText(input?.sessionID) || !isText(input?.callID)) {
    throw new Error(`${PREFIX}: the call has no session or call id.`);
  }
  if (!KNOWN.has(input.tool)) throw new Error(`${PREFIX}: the webapp does not run the tool \`${input.tool}\`.`);
  const answer = hookAnswer(state, input.tool, output?.args, env, spawn);
  if (answer.deny) throw new Error(isText(answer.message) ? answer.message : `${PREFIX} by its policy.`);
}

function shellEnv(state, output) {
  output.env ??= {};
  output.env[PASSWORD] = "";
  if (isText(state.scope)) output.env[VARIABLE] = state.scope;
  for (const [name, value] of Object.entries(state.settings?.xdg ?? {})) output.env[name] = value;
}

export const ChitraguptaWebapp = async (_context, deps = {}) => {
  const env = deps.env ?? process.env;
  const spawn = deps.spawn ?? spawnSync;
  const state = load(env, deps.read ?? readFileSync, deps.write ?? writeFileSync);
  return {
    "tool.execute.before": async (input, output) => before(state, input, output, env, spawn),
    "shell.env": async (_input, output) => shellEnv(state, output),
  };
};
