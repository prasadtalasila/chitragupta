import { cpSync, mkdirSync, readdirSync, utimesSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export interface SampleOptions {
  refiled?: boolean;
  version?: string;
}

function aged(folder: string, when: Date): void {
  for (const entry of readdirSync(folder, { withFileTypes: true })) {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) aged(path, when);
    else utimesSync(path, when, when);
  }
}

export function copySample(from: string, project: string, refiled: boolean | undefined): void {
  cpSync(from, project, { recursive: true });
  if (refiled) aged(join(project, "content", "review"), new Date(Date.now() - 60_000));
}

export function installedAs(version: string, scratch: string): string {
  const site = join(scratch, "site");
  const metadata = join(site, `chitragupta_cli-${version}.dist-info`);
  mkdirSync(metadata, { recursive: true });
  writeFileSync(join(metadata, "METADATA"), `Metadata-Version: 2.1\nName: chitragupta-cli\nVersion: ${version}\n`);
  return site;
}
