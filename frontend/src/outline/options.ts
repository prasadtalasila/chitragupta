import { computed, type Ref, ref } from "vue";

import { Refusal } from "@/api/client";
import { blank, type Field, fieldsOf, placed, problemsOf, toQuery, type Values } from "@/runs/fields";
import { resolve, shownFields, startOf } from "@/runs/runs";
import { specFor, writeView } from "@/runs/specs";
import type { Run } from "@/workspace/catalogue";

const RUNS = {
  search: { read: "GET /api/draft/retrieve/search", log: "POST /api/draft/retrieve/search/log" },
  evidence: { read: "GET /api/draft/retrieve/evidence", log: "POST /api/draft/retrieve/evidence/log" },
} as const satisfies Record<string, Record<string, Run>>;

// Filled by the page itself, never by a field.
const OWN = { query: "", citekey: "", log: "" };

// The command's options, the log's own among them only while the run is logged.
export function useOptions(kind: keyof typeof RUNS, logging: Readonly<Ref<boolean>>) {
  const read = resolve(RUNS[kind].read).view;
  const log = writeView(RUNS[kind].log.slice("POST ".length));
  const all = ref<Field[]>([]);
  const values = ref<Values>({});
  const problems = ref<Record<string, string>>({});
  // The core refuses the section's own text beside paragraphs, so it is offered only with whole papers.
  const fields = computed(() => all.value.filter(({ name }) => (logging.value || name in read.fields) && (name !== "y_prev" || values.value.unit === "document")));
  let loading: Promise<void> | null = null;

  async function load(): Promise<void> {
    all.value = shownFields(fieldsOf(await specFor(log.leaf), log), OWN, RUNS[kind].log);
    values.value = startOf(all.value, blank(all.value));
  }

  // A load that failed is forgotten, so the next use asks again.
  function ready(): Promise<void> {
    return (loading ??= load().catch((error: unknown) => {
      loading = null;
      throw error;
    }));
  }
  void ready().catch(() => undefined);

  // Null: a value cannot be sent, and its field says why.
  async function given(): Promise<Record<string, string> | null> {
    await ready();
    problems.value = problemsOf(fields.value, values.value);
    return Object.keys(problems.value).length ? null : (toQuery(fields.value, values.value) as Record<string, string>);
  }

  function refused(error: unknown): boolean {
    const found = error instanceof Refusal && error.code === "422" ? placed(error.detail, fields.value, values.value) : null;
    if (found) problems.value = found;
    return found !== null;
  }

  return { kind, view: log, values, problems, fields, ready, given, refused };
}

export type Options = ReturnType<typeof useOptions>;
