import type { DiffPayload } from "@/api/generated/draft/diff";
import { getOutput, postWrite } from "@/api/outputs";
import { nameOf } from "@/outputs/files";
import { writeView } from "@/runs/specs";
import { logged } from "@/stores/console";

const DIFF = "/api/draft/diff";
const REDLINE = "/api/draft/diff/redline";

export interface Diffed {
  changed: boolean;
  text: string;
  // Read with its report and kept: a later diff leaves another version's PDF at the same path.
  pdf: { name: string; blob: Blob } | null;
}

export async function diffed(draft: string, against: string, redline = false): Promise<Diffed> {
  const view = writeView(redline ? REDLINE : DIFF);
  const payload = await logged(view.leaf, postWrite(view, { draft, against }), { open: false });
  // The route adds the two paths to the payload `--json` prints.
  const { has_changes: changed, report_file: report, redline: path } = payload as unknown as DiffPayload & { report_file: string; redline: string | null };
  const [text, blob] = await Promise.all([getOutput(report).then((found) => found.text()), path === null ? null : getOutput(path)]);
  return { changed, text, pdf: blob && { name: nameOf(path!), blob } };
}
