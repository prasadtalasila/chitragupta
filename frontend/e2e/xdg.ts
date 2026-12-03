import { mkdirSync } from "node:fs";
import { join } from "node:path";

// The webapp builds its OpenCode home under XDG_DATA_HOME: never the person's own.
export function scratchXdg(scratch: string): Record<string, string> {
  const found: Record<string, string> = {};
  for (const name of ["XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"]) {
    found[name] = join(scratch, name.toLowerCase());
    mkdirSync(found[name], { mode: 0o700 });
  }
  return found;
}
