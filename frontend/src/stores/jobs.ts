import { defineStore } from "pinia";
import { markRaw } from "vue";

import { HINT, noticeOf, retryDelay } from "@/agent/problems";
import { Refusal } from "@/api/client";
import { cancelJob, currentJob, type EnrichBody, type JobMessage, type JobReader, type JobState, openJob, startEnrich, startSync, type SyncBody, type Verb } from "@/api/jobs";
import { consoleText, shellCommand } from "@/console/text";
import { applyMessage, emptyView, type JobView, type Listed, outcomeWord } from "@/jobs/reduce";
import { useConsoleStore } from "@/stores/console";
import { useCorpusStore } from "@/stores/corpus";
import { useExplorerStore } from "@/stores/explorer";
import { useDetailStore } from "@/stores/detail";
import { useLandingStore } from "@/stores/landing";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import { useStepsStore } from "@/stores/steps";
import { useOutcomeStore } from "@/stores/outcome";
import { usePaperStore } from "@/stores/paper";
import { useStatusStore } from "@/stores/status";

interface Control {
  controller: AbortController | null;
  timer: ReturnType<typeof setTimeout> | null;
  attempt: number;
}

const RETRIED = new Set(["no answer", "503"]);
const NAMES: Record<Verb, string> = { "corpus sync": "Sync", enrich: "Enrich" };

// null: the stream broke or the server is not answering, so attach again.
export function streamProblem(error: unknown): string | null {
  if (!(error instanceof Refusal) || RETRIED.has(error.code)) return null;
  if (error.code === "401" || error.code === "403") return `The server refused this page (${error.code}). ${HINT}`;
  if (error.code === "404") return "The server no longer knows this job; it may have restarted.";
  return `The job's progress could not be read (${error.code}).`;
}

function jobText(view: JobView): string {
  const ended = view.terminal ? [consoleText(Object.fromEntries(Object.entries(view.terminal).filter(([key]) => key !== "kind")))] : [];
  return [...view.notices, ...ended].join("\n");
}

// The read views a finished job may have changed, each asked again only if it was loaded.
function refreshReads(): void {
  const status = useStatusStore();
  if (status.summaryState !== "idle") void status.refresh();
  const landing = useLandingStore();
  if (landing.state !== "idle") void landing.load();
  useCorpusStore().forget();
  useExplorerStore().forget();
  usePaperStore().forget();
  useDetailStore().forgetFigures();
  void useLedgerTitlesStore().reload();
  useOutcomeStore().forget();
  const steps = useStepsStore();
  for (const draft of Object.keys(steps.drafts)) void steps.refresh(draft);
}

export const useJobsStore = defineStore("jobs", {
  state: () => ({
    view: emptyView(),
    loaded: false,
    // Whether the page that shows the job is open.
    shown: false,
    // Whether the person has seen the last job's outcome; the status bar shows it until they have.
    seen: true,
    starting: false,
    stopping: false,
    notice: null as string | null,
    problem: null as string | null,
    offline: false,
    ledgerEpoch: 0,
    // The stale keys the last sync in this server reported, for the confirmation to list.
    lastStale: null as Listed[] | null,
    announcement: "",
    // The console entry of the job a person started here, which its lines update.
    entry: null as number | null,
    control: markRaw<Control>({ controller: null, timer: null, attempt: 0 }),
  }),
  getters: {
    running: (state): boolean => state.view.job !== null && state.view.job.state !== "ended",
  },
  actions: {
    // Once: the status bar mounts again on each width and screen, and keeps the stream it has.
    async load(): Promise<void> {
      if (this.loaded) return;
      this.loaded = true;
      await this.find();
    },
    async find(): Promise<void> {
      let job: JobState | null;
      try {
        job = await currentJob();
      } catch {
        return;
      }
      if (job !== null) await this.follow(job, false);
    },
    async follow(job: JobState, announce: boolean): Promise<void> {
      this.detach();
      this.$patch({ view: emptyView(job), problem: null, offline: false });
      this.control.attempt = 0;
      if (announce) this.announcement = `${NAMES[job.verb]} started.`;
      await this.attach();
    },
    async start(verb: Verb, body: SyncBody | EnrichBody): Promise<void> {
      this.$patch({ starting: true, notice: null });
      try {
        const job = verb === "corpus sync" ? await startSync(body as SyncBody) : await startEnrich(body as EnrichBody);
        this.entry = useConsoleStore().add({ command: job.command ? shellCommand(job.command) : null, title: verb, text: "", failed: false, running: true });
        await this.follow(job, true);
      } catch (error) {
        useConsoleStore().refused(verb, error);
        this.notice = noticeOf(error);
        if (error instanceof Refusal && error.refusal?.reason === "conflict") await this.find();
      } finally {
        this.starting = false;
      }
    },
    async cancel(): Promise<void> {
      const job = this.view.job;
      if (job === null || job.state !== "running") return;
      this.$patch({ stopping: true, notice: null });
      try {
        const answered = await cancelJob(job.id);
        // Only `cancelling`: an end the reply already reports must still reach `receive`, which runs `ended`.
        if (this.view.job?.id === answered.id && this.view.job.state === "running" && answered.state === "cancelling") this.view.job = answered;
      } catch (error) {
        this.notice = noticeOf(error);
      } finally {
        this.stopping = false;
      }
    },
    detach(): void {
      this.control.controller?.abort();
      this.control.controller = null;
      if (this.control.timer !== null) clearTimeout(this.control.timer);
      this.control.timer = null;
    },
    async attach(): Promise<void> {
      this.detach();
      const job = this.view.job!;
      const controller = new AbortController();
      this.control.controller = controller;
      let read: JobReader;
      try {
        read = await openJob(job, this.view.lastId, controller.signal);
      } catch (error) {
        return this.lost(controller, error);
      }
      void this.pump(read, controller);
    },
    async pump(read: JobReader, controller: AbortController): Promise<void> {
      try {
        await read((message) => this.receive(message));
      } catch (error) {
        return this.lost(controller, error);
      }
      this.lost(controller, null);
    },
    receive(message: JobMessage): void {
      this.offline = false;
      this.control.attempt = 0;
      const before = this.view.job?.state;
      if (!applyMessage(this.view, message)) return;
      if (this.entry !== null) {
        const command = this.view.job?.command;
        useConsoleStore().update(this.entry, { text: jobText(this.view), ...(command ? { command: shellCommand(command) } : {}) });
      }
      if (before !== "ended" && this.view.job?.state === "ended") this.ended(this.view.job);
    },
    ended(job: JobState): void {
      this.ledgerEpoch += 1;
      this.seen = this.shown;
      this.announcement = `${NAMES[job.verb]} ended: ${outcomeWord(job)}.`;
      if (this.entry !== null) useConsoleStore().update(this.entry, { running: false, failed: ![null, "result"].includes(job.outcome), ended: this.announcement });
      this.entry = null;
      if (job.verb === "corpus sync") this.lastStale = [...this.view.stale];
      refreshReads();
    },
    lost(controller: AbortController, error: unknown): void {
      // A stream this store replaced or let go of ends quietly, as does one whose job ended.
      if (controller !== this.control.controller) return;
      this.control.controller = null;
      if (this.view.job?.state === "ended") return;
      this.problem = streamProblem(error);
      if (this.problem) {
        if (this.entry !== null) useConsoleStore().update(this.entry, { running: false, failed: true, ended: `${NAMES[this.view.job!.verb]} lost: ${this.problem}` });
        this.entry = null;
        return;
      }
      this.offline = true;
      const delay = retryDelay(this.control.attempt);
      this.control.attempt += 1;
      this.control.timer = setTimeout(() => void this.attach(), delay);
    },
    show(shown: boolean): void {
      this.shown = shown;
      if (shown) this.seen = true;
    },
  },
});
