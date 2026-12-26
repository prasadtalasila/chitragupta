import { ref } from "vue";
import { useRouter } from "vue-router";

import { gateLines } from "@/actions/lines";
import { unitContract } from "@/api/unit";
import type { UnitAcceptManyPayload } from "@/api/generated/draft/unit/accept-many";
import { writeProblem } from "@/api/problems";
import { gate } from "@/api/reads";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { type DraftView, draftLocation } from "@/lib/draftUrls";
import { useBookStore } from "@/stores/book";
import { logged } from "@/stores/console";
import { useStepsStore } from "@/stores/steps";

import { acceptedLines, type ChapterLine, contractLines, label, relative, writeRequest } from "./chapters";

export interface BookResult {
  title: string;
  lines: readonly string[];
  problem?: string | null;
  agenda?: { title: string; draft: string }[];
  actions?: { label: string; run: () => void }[];
}

const SOURCES = { action: "Accept", choose: "sources" };

export function useChapters(book: () => string) {
  const books = useBookStore();
  const steps = useStepsStore();
  const router = useRouter();
  const fill = useFillPrompt();
  const result = ref<BookResult | null>(null);
  const busy = ref(false);

  async function showing(title: string, make: () => Promise<Omit<BookResult, "title"> | null>): Promise<void> {
    busy.value = true;
    try {
      const made = await make();
      if (made !== null) result.value = { title, ...made };
    } catch (error) {
      result.value = { title, lines: [], problem: relative(writeProblem(error), book()) };
    } finally {
      busy.value = false;
    }
  }

  async function open(line: ChapterLine, query: Record<string, string> = {}, view?: DraftView): Promise<void> {
    void router.push(await draftLocation(line.draft, query, view));
  }

  function gated(title: string, chosen: ChapterLine[]): Promise<void> {
    return showing(title, async () => {
      const checked = await Promise.all(chosen.filter((line) => line.state !== "unwritten").map((line) => logged("draft gate", gate(line.draft))));
      void Promise.all(chosen.map((line) => steps.refresh(line.draft)));
      return { lines: checked.flatMap((payload) => gateLines(payload)).map((text) => relative(text, book())) };
    });
  }

  function agendas(title: string, chosen: ChapterLine[]): Promise<void> {
    return showing(title, async () => {
      const filed = chosen.filter((line) => line.state !== "unwritten");
      await Promise.all(filed.map((line) => steps.refresh(line.draft)));
      return { lines: filed.length ? [] : ["No chapter is written yet."], agenda: filed.map((line) => ({ title: label(line), draft: line.draft })) };
    });
  }

  function contract(line: ChapterLine): Promise<void> {
    return showing(`Unit contract: ${label(line)}`, async () => ({ lines: contractLines(await logged("draft unit contract", unitContract(book(), line.units[0]!))) }));
  }

  // The unit's contract, never its text: the request is the person's to read and send.
  function write(line: ChapterLine): Promise<void> {
    return showing(`Write: ${label(line)}`, async () => {
      const request = writeRequest(await unitContract(book(), line.units[0]!));
      await fill(request, `A request to write ${label(line)} was added to the prompt; hand the draft to the agent before you send it`);
      return null;
    });
  }

  function accept(line: ChapterLine): Promise<void> {
    const unit = line.units[0]!;
    return showing(`Accept: ${label(line)}`, async () => {
      const done = await confirmThen("/api/draft/unit/accept", { book: book(), unit }, SOURCES);
      if (done === null) return null;
      void books.refresh(book());
      void steps.refresh(line.draft);
      return authoredShown(done, `Accepted ${unit} at digest ${String(done.payload.input_digest)}.`);
    });
  }

  function acceptMany(chosen: ChapterLine[]): Promise<void> {
    return showing("Accept chapters", async () => {
      const units = chosen.flatMap((line) => line.units);
      const done = await confirmThen("/api/draft/unit/accept-many", { book: book(), units }, { action: `Accept ${chosen.length}` });
      if (done === null) return null;
      const payload = done.payload as unknown as UnitAcceptManyPayload;
      void books.refresh(book());
      for (const line of chosen) void steps.refresh(line.draft);
      const refused = new Set(payload.units.filter((row) => !row.accepted).map((row) => row.unit));
      return {
        lines: acceptedLines(payload, chosen, book()),
        actions: chosen
          .filter((line) => line.units.some((unit) => refused.has(unit)))
          .flatMap((line) => [
            { label: `Open ${label(line)}`, run: () => void open(line) },
            { label: `Show the citation check for ${label(line)}`, run: () => void gated(`Citations: ${label(line)}`, [line]) },
          ]),
      };
    });
  }

  return { result, busy, open, gated, agendas, contract, write, accept, acceptMany };
}
