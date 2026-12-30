import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));

// A read command's `--json` document, run beside the server on the same project.
export function cliJson<T>(project: string, argv: readonly string[]): T {
  const named = process.env.CHITRAGUPTA_PYTHON ?? "python3";
  const python = named.includes("/") ? resolve(named) : named;
  try {
    return JSON.parse(execFileSync(python, ["-m", ...argv, "--json"], { cwd: project, env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: project }, encoding: "utf8" })) as T;
  } catch (error) {
    return JSON.parse((error as { stdout: string }).stdout) as T;
  }
}

// Every path, size, mtime and content under the project, so a test can show a session wrote nothing.
export function projectState(project: string): string {
  const hash = createHash("sha256");
  const walk = (directory: string): void => {
    for (const name of readdirSync(directory).sort()) {
      const path = join(directory, name);
      const info = statSync(path);
      hash.update(`${path}\0${info.size}\0${info.mtimeMs}\0`);
      if (info.isDirectory()) walk(path);
      else hash.update(readFileSync(path));
    }
  };
  walk(project);
  return hash.digest("hex");
}

const CONTROLS = "button, a, [role=tab], [role=separator], input, textarea, select";

export function smallTargets(page: Page, within = "body"): Promise<string[]> {
  return page.$$eval(CONTROLS, (controls, part) =>
    controls
      .filter((control) => control.closest(part) && control.checkVisibility())
      .map((control) => ({ name: control.textContent || control.getAttribute("aria-label"), box: control.getBoundingClientRect() }))
      .filter(({ box }) => box.width < 44 || box.height < 44)
      .map(({ name }) => name ?? ""),
    within,
  );
}
