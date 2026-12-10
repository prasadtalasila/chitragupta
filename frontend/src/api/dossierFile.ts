import { getBlob, getPayload, postJson } from "@/api/client";
import type { DossierFile } from "@/api/generated/api/dossier-file";
import validateFile from "@/api/generated/api/dossier-file.validate.js";
import type { DossierFiles } from "@/api/generated/api/dossier-files";
import validateFiles from "@/api/generated/api/dossier-files.validate.js";
import type { DossierSaved } from "@/api/generated/api/dossier-saved";
import validateSaved from "@/api/generated/api/dossier-saved.validate.js";
import { at } from "@/api/steps";

export function getDossierFile(draft: string, name: string): Promise<DossierFile> {
  return getPayload(at("/api/draft/dossier/file", { draft, name }), validateFile);
}

export function getDossierFiles(draft: string): Promise<DossierFiles> {
  return getPayload(at("/api/draft/dossier/files", { draft }), validateFiles);
}

export async function saveDossierFile(draft: string, name: string, text: string, expect: string): Promise<DossierSaved> {
  return (await postJson("/api/draft/dossier/file", { draft, name, text, expect }, validateSaved))!;
}

export function getFigure(draft: string, path: string): Promise<Blob> {
  return getBlob(at("/api/draft/figure", { draft, path }));
}

// The page's CSP admits `data:` images and no blob: URL.
export async function dataUrlOf(blob: Blob): Promise<string> {
  let binary = "";
  for (const byte of new Uint8Array(await blob.arrayBuffer())) binary += String.fromCharCode(byte);
  return `data:${blob.type};base64,${btoa(binary)}`;
}
