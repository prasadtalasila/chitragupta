// Records the session's running token total when OpenCode goes idle, as the
// Stop hooks do on Claude Code and Codex (docs/HOOKS.md). Advisory: the
// hook's result, and any failure to run it, is ignored, so nothing here can
// reach the session.
import { runHook } from "../chitragupta/gate.js";

// The Stop hooks' bound in .claude/settings.json and .codex/hooks.json:
// spawnSync holds OpenCode's event loop for as long as the hook runs.
const TOKEN_HOOK_TIMEOUT_MS = 10_000;

export const ChitraguptaTokens = async (_context, run = runHook) => ({
  event: async ({ event } = {}) => {
    const sessionID = event?.properties?.sessionID;
    if (event?.type !== "session.idle" || !sessionID) return;
    try {
      run(
        "token_hook.py",
        { harness: "opencode", session_id: sessionID },
        undefined,
        undefined,
        TOKEN_HOOK_TIMEOUT_MS,
      );
    } catch {
      // advisory: a token total is never worth a failed turn
    }
  },
});
