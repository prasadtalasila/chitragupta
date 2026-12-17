import { defineStore } from "pinia";
import { markRaw } from "vue";

import { noticeOf } from "@/agent/problems";
import { type AssembleBody, type AssembleJob, assemblyOf, currentAssembly, startAssembly, stopAssembly } from "@/api/assemble";
import { Refusal } from "@/api/client";
import { type Assembly, findings } from "@/book/assemble";
import { shellCommand } from "@/console/text";

import { useBookStore } from "./book";
import { useConsoleStore } from "./console";

// The status file is the run's record, so a reload or a second window reads the same one; the job says whether anything still writes it.
export const POLL = 1000;

interface Control {
  timer: ReturnType<typeof setTimeout> | null;
}

export type Options = Omit<AssembleBody, "book" | "confirmed">;

// One assembly at a time, whichever book: the server keeps one slot for the lane.
export const useAssembleStore = defineStore("assemble", {
  state: () => ({
    job: null as AssembleJob | null,
    // The status file of the last run of `book`, as `draft book status` reads it.
    assembly: null as Assembly | null,
    book: null as string | null,
    starting: false,
    stopping: false,
    notice: null as string | null,
    offline: false,
    entry: null as number | null,
    control: markRaw<Control>({ timer: null }),
  }),
  getters: {
    running: (state): boolean => state.job !== null && state.job.state !== "ended",
  },
  actions: {
    async attach(book: string): Promise<void> {
      const was = this.running || this.entry !== null;
      this.$patch({ book, assembly: null });
      this.cancelTimer();
      if (!(await this.look())) return;
      if (this.running) this.schedule();
      else if (was) this.ended();
    },
    // The lane's job and the book's status file, asked together; false when the server did not answer.
    async look(): Promise<boolean> {
      try {
        [this.job, this.assembly] = await Promise.all([currentAssembly(), assemblyOf(this.book!).then((found) => found.assembly)]);
        this.offline = false;
      } catch {
        this.offline = true;
      }
      return !this.offline;
    },
    async start(book: string, options: Options): Promise<void> {
      this.$patch({ starting: true, notice: null });
      try {
        this.job = await startAssembly({ ...options, book, confirmed: true });
        this.book = book;
        this.entry = useConsoleStore().add({ command: this.job.command ? shellCommand(this.job.command) : null, title: "draft book assemble", text: "", failed: false, running: true });
        this.schedule();
      } catch (error) {
        useConsoleStore().refused("draft book assemble", error);
        this.notice = noticeOf(error);
        if (error instanceof Refusal && error.refusal?.reason === "conflict") await this.attach(book);
      } finally {
        this.starting = false;
      }
    },
    async stop(): Promise<void> {
      if (this.job === null || this.job.state !== "running") return;
      this.$patch({ stopping: true, notice: null });
      try {
        this.job = await stopAssembly(this.job.id);
      } catch (error) {
        this.notice = noticeOf(error);
      } finally {
        this.stopping = false;
      }
    },
    schedule(): void {
      this.cancelTimer();
      this.control.timer = setTimeout(() => void this.poll(), POLL);
    },
    cancelTimer(): void {
      if (this.control.timer !== null) clearTimeout(this.control.timer);
      this.control.timer = null;
    },
    async poll(): Promise<void> {
      if (await this.look()) this.report();
      if (this.running || this.offline) this.schedule();
      else this.ended();
    },
    // The console entry of the run this page started shows each step as the file reports it.
    report(): void {
      if (this.entry !== null && this.assembly) useConsoleStore().update(this.entry, { text: findings(this.assembly).join("\n") });
    },
    // The pipeline's Assemble stop reads the files the run wrote, so it is read again once the run is over.
    ended(): void {
      void useBookStore().refresh(this.book!);
      if (this.entry === null) return;
      const outcome = this.job?.outcome ?? "lost";
      const failed = outcome !== "result";
      useConsoleStore().update(this.entry, { running: false, failed, ended: failed ? `Assembly ${outcome}.` : "Assembly finished." });
      this.entry = null;
    },
    // The page leaves: the run goes on in the server, and the next visit finds it again.
    detach(): void {
      this.cancelTimer();
    },
  },
});
