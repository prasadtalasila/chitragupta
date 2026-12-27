import { nextTick, type Ref, ref, watch } from "vue";

import { getDossierFile, getDossierFiles } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import { loadProblem } from "@/api/problems";
import { sameLine } from "@/document/place";

import { useEvery } from "./hold";

interface Reader {
  topLine(): number;
  scrollToLine(line: number): void;
  topAt(line: number): number;
  scroller(): HTMLElement;
}

interface Shown {
  draft: () => string;
  // One of the dossier's own files; none is the draft.
  name: () => string | null | undefined;
  tex: Ref<boolean>;
  reader: Ref<Reader | null>;
  held: Readonly<Ref<boolean>>;
  // Another text than the one shown was read.
  changed: () => void;
}

// The file as it is on disk, for Read, and read again every two seconds while the agent holds the draft.
export function useShownText({ draft, name, tex, reader, held, changed }: Shown) {
  const text = ref<string | null>(null);
  // The fingerprint of the text on disk that Read view shows, which its Source cards must have been read from.
  const expect = ref("");
  const problem = ref<string | null>(null);

  // Text put above or below the reader's place leaves it where it is.
  async function show(next: string): Promise<void> {
    const [before, was] = [text.value, reader.value];
    text.value = next;
    if (before === null || before === next || !was) return;
    const line = was.topLine();
    const past = was.scroller().scrollTop - was.topAt(line);
    changed();
    await nextTick();
    const [now, at] = [reader.value!, sameLine(before, next, line)];
    if (tex.value) now.scrollToLine(at);
    else now.scroller().scrollTop = now.topAt(at) + past;
  }

  // Only the latest answer is shown. `again`: Read's text is shown and only being refreshed, so a failure keeps it,
  // and the next cards that say it is out of date ask again.
  let asked = 0;
  let reloadedFor: string | null = null;
  async function load(again = false): Promise<void> {
    const mine = ++asked;
    if (!again) problem.value = null;
    try {
      const file = name();
      const found = file ? await getDossierFile(draft(), file) : await getDraftText(draft());
      if (mine !== asked) return;
      const absent = problem.value !== null;
      problem.value = null;
      expect.value = found.expect;
      await show(found.text);
      if (absent) changed();
    } catch (error) {
      if (mine !== asked) return;
      if (again) reloadedFor = null;
      else problem.value = loadProblem(error, "list") ?? "The server is not answering.";
    }
  }

  // A file not there yet is looked for in the dossier's list, since asking for it is a failed request each time.
  async function again(): Promise<void> {
    const file = name();
    const listed = file && problem.value !== null ? await getDossierFiles(draft()).catch(() => null) : null;
    if (!file || problem.value === null || listed?.files.some((found) => found.name === file)) await load(true);
  }

  // The cards were read from a newer file than Read shows: it is read again, once for each such file.
  function outdated(fingerprint: string): void {
    if (fingerprint === reloadedFor) return;
    reloadedFor = fingerprint;
    void load(true);
  }

  watch(() => name() ?? draft(), () => load(), { immediate: true });
  useEvery(() => held.value, again);

  return { text, expect, problem, load, outdated };
}
