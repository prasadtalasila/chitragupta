import { getPayload, postFile } from "@/api/client";
import type { UploadedBackup } from "@/api/generated/api/uploaded-backup";
import validateUploaded from "@/api/generated/api/uploaded-backup.validate.js";
import type { DossierBackupsPayload } from "@/api/generated/draft/dossier/backups";
import validateBackups from "@/api/generated/draft/dossier/backups.validate.js";
import { at } from "@/api/steps";

// Apart from `api/drafts.ts`, which every screen loads: these validators come with the pages that need them.
export function listBackups(draft?: string): Promise<DossierBackupsPayload> {
  const path = "/api/draft/dossier/backups";
  return getPayload(draft === undefined ? path : at(path, { draft }), validateBackups);
}

export function uploadBackup(file: File, signal: AbortSignal, draft?: string): Promise<UploadedBackup> {
  const asked = { name: file.name, ...(draft === undefined ? {} : { draft }) };
  return postFile(at("/api/draft/dossier/backups/upload", asked), file, validateUploaded, signal);
}
