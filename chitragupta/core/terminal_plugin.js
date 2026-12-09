// This file exports one plugin only: OpenCode loads every export of a plugin file as a plugin.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HOOK_TIMEOUT_MS = 10_000;
const PREFIX = "chitragupta: refused";
const POLICY = join(dirname(fileURLToPath(import.meta.url)), "..", "chitragupta", "policy.json");

const isText = (value) => typeof value === "string" && value !== "";

function load(path, read) {
  let policy;
  try {
    policy = JSON.parse(read(path, "utf8"));
  } catch {
    return { problem: "its policy.json could not be read" };
  }
  const argv = policy?.argv;
  if (!Array.isArray(argv) || argv.length === 0 || !argv.every(isText)) {
    return { problem: "its policy.json has no usable command" };
  }
  return { argv };
}

function hookAnswer(state, input, args, env, spawn) {
  const call = isText(input.callID) ? input.callID : null;
  const session = isText(input.sessionID) ? input.sessionID : null;
  const result = spawn(state.argv[0], state.argv.slice(1), {
    input: JSON.stringify({ tool: input.tool, args: args ?? {}, cwd: state.cwd, call, session }),
    cwd: state.cwd,
    encoding: "utf8",
    timeout: HOOK_TIMEOUT_MS,
    env,
  });
  if (result.error || result.status !== 0) {
    const detail = String(result.error ?? result.stderr ?? "").trim();
    throw new Error(`${PREFIX}: its policy hook failed; run \`chitragupta doctor\`. ${detail}`.trim());
  }
  try {
    const answer = JSON.parse(result.stdout);
    if (typeof answer?.deny === "boolean") return answer;
  } catch {
    // read as unreadable below
  }
  throw new Error(`${PREFIX}: its policy hook's answer could not be read; run \`chitragupta doctor\`.`);
}

function before(state, input, output, env, spawn) {
  if (state.problem) {
    throw new Error(`${PREFIX}: the policy plugin is not set up (${state.problem}); run \`chitragupta doctor\`.`);
  }
  if (!isText(input?.tool)) throw new Error(`${PREFIX}: the call names no tool.`);
  const answer = hookAnswer(state, input, output?.args, env, spawn);
  if (answer.deny) throw new Error(isText(answer.message) ? answer.message : `${PREFIX} by its policy.`);
}

// Relative paths in a call are OpenCode's directory's, which the hook resolves them against.
export const ChitraguptaPolicy = async (context, deps = {}) => {
  const env = deps.env ?? process.env;
  const spawn = deps.spawn ?? spawnSync;
  const cwd = isText(context?.directory) ? context.directory : process.cwd();
  const state = { ...load(deps.policy ?? POLICY, deps.read ?? readFileSync), cwd };
  return {
    "tool.execute.before": async (input, output) => before(state, input, output, env, spawn),
  };
};
