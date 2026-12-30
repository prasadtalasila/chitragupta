import { defineStore } from "pinia";

import { newControl, PATIENCE_MS } from "@/agent/control";
import { type Choice, NO_CHOICE } from "@/agent/modelChoice";
import { noticeOf, problemOf, retryDelay } from "@/agent/problems";
import { type Answer, applyEvent, type Conversation, emptyConversation } from "@/agent/reduce";
import { forgetSession, newTab, saveChoice, savedChoice, saveSession, savedSession, sayHold, tabOf } from "@/agent/tab";
import { answerApproval, cancelReading, chooseScope, type EventReader, interrupt, openSession, rollBack, sendPrompt, startNew } from "@/api/agent";
import { Refusal } from "@/api/client";
import type { AgentEvent } from "@/api/generated/webapp/agent-event";
import { writeProblem } from "@/api/problems";
import { consoleText } from "@/console/text";
import { useConnectionStore } from "@/stores/connection";
import { useConsoleStore } from "@/stores/console";

export type View = "superseded" | "error" | "offline" | "loading" | "empty" | "conversation";

export const useAgentStore = defineStore("agent", {
  state: () => ({
    ...emptyConversation(),
    tab: tabOf(window),
    draftText: "",
    // Sent with every prompt; the first one fixes it.
    choice: savedChoice(window),
    history: [] as string[],
    notice: null as string | null,
    // Why the last answer to this card was refused, shown beside its buttons.
    cardNotice: null as { request: string; text: string } | null,
    sending: false,
    // A hand-over or take-back in flight, and why the last one was refused.
    choosing: false,
    scopeNotice: null as string | null,
    rolling: false,
    rollbackNotice: null as string | null,
    earlier: false,
    superseded: false,
    // The first session has taken longer than a page waits for it.
    late: false,
    // Bumped per applied event, so the conversation can follow the stream without a deep watch.
    revision: 0,
    control: newControl(),
  }),
  getters: {
    view(): View {
      if (this.superseded) return "superseded";
      if (this.problem) return "error";
      if (useConnectionStore().link === "offline") return "offline";
      if (!this.session || this.session.state === "starting") return "loading";
      return this.items.length ? "conversation" : "empty";
    },
    // A session may still come any moment, and say the agent writes a draft.
    awaited(): boolean {
      return this.session === null && this.view === "loading" && !this.late;
    },
    // The draft this tab's agent holds. A superseded tab hears no more of its session, so it knows of none.
    holding(): string | null {
      return this.superseded ? null : (this.session?.binding?.draft ?? null);
    },
    // Whether this tab may hand a draft over now.
    canHand(): boolean {
      return this.session !== null && !this.superseded && !this.choosing;
    },
    // Why not, where the button's own page does not already say.
    cannotHand(): string | null {
      return this.superseded ? "This conversation is open in another tab." : null;
    },
    waiting(): boolean {
      return this.pending.length > 0;
    },
    canSend(): boolean {
      const ready = this.view === "empty" || this.view === "conversation";
      return ready && !this.waiting && !this.running && !this.sending && this.draftText.trim() !== "";
    },
  },
  actions: {
    detach(): void {
      this.control.controller?.abort();
      this.control.controller = null;
      if (this.control.timer !== null) clearTimeout(this.control.timer);
      this.control.timer = null;
    },
    async attach(): Promise<void> {
      this.detach();
      this.control.patience ??= setTimeout(() => (this.late = true), PATIENCE_MS);
      const controller = new AbortController();
      this.control.controller = controller;
      let read: EventReader;
      try {
        read = await openSession(this.tab, savedSession(window), controller.signal, this.lastSeq);
      } catch (error) {
        return this.lost(controller, error);
      }
      void this.pump(read, controller);
    },
    async pump(read: EventReader, controller: AbortController): Promise<void> {
      try {
        await read((event) => this.receive(event));
      } catch (error) {
        return this.lost(controller, error);
      }
      this.lost(controller, null);
    },
    receive(event: AgentEvent): void {
      useConnectionStore().link = "connected";
      this.control.attempt = 0;
      if (event.kind === "session" && this.session === null) this.earlier = event.session_id !== null;
      const held = this.session?.binding?.draft;
      if (!applyEvent(this.$state as Conversation, event)) return;
      if (this.session?.binding?.draft !== held) sayHold(window);
      this.revision += 1;
      if (event.kind === "models" && event.fixed && event.choice.model) this.pick(event.choice);
      // Codex and OpenCode name a conversation before its first prompt; an empty one is not worth resuming.
      const begun = this.items.some((item) => item.kind === "prompt");
      if (begun && this.session?.session_id) saveSession(window, this.session.session_id);
    },
    lost(controller: AbortController, error: unknown): void {
      // A stream this store replaced or let go of ends quietly.
      if (controller !== this.control.controller) return;
      this.control.controller = null;
      useConnectionStore().link = "offline";
      this.superseded = this.closed === "superseded";
      this.problem = problemOf(error) ?? this.problem;
      if (this.superseded || this.problem) return;
      const delay = retryDelay(this.control.attempt);
      this.control.attempt += 1;
      this.control.timer = setTimeout(() => void this.attach(), delay);
    },
    async takeOver(): Promise<void> {
      this.tab = newTab(window);
      forgetSession(window);
      this.$patch((state) => Object.assign(state, emptyConversation(), { superseded: false, earlier: false }));
      useConnectionStore().link = "connecting";
      await this.attach();
    },
    pick(choice: Choice): void {
      this.choice = { ...choice };
      saveChoice(window, this.choice);
    },
    async send(): Promise<void> {
      if (!this.canSend) return;
      const text = this.draftText;
      this.sending = true;
      this.notice = null;
      try {
        await this.post(text, true);
        this.history.push(text);
        if (this.draftText === text) this.draftText = "";
      } catch (error) {
        this.notice = noticeOf(error);
        // A saved choice the agent no longer offers would refuse every prompt.
        if (this.choice.model && error instanceof Refusal && error.code === "422") {
          this.pick(NO_CHOICE);
          this.notice += ". Send again to use the agent's own setting.";
        }
      } finally {
        this.sending = false;
      }
    },
    async post(text: string, again: boolean): Promise<void> {
      try {
        await sendPrompt(this.tab, text, this.choice);
      } catch (error) {
        // The server let the tab's session go: attach afresh, then send once more.
        if (!again || !(error instanceof Refusal) || error.code !== "404") throw error;
        await this.attach();
        await this.post(text, false);
      }
    },
    // Appends after a blank line and edits nothing already in the box: the person sees what will be sent.
    quote(block: string): void {
      const ending = this.draftText.length - this.draftText.replace(/\n+$/, "").length;
      const gap = this.draftText === "" ? 0 : Math.max(0, 2 - ending);
      this.draftText += "\n".repeat(gap) + block;
    },
    recall(): void {
      const last = this.history.at(-1);
      if (this.draftText === "" && last !== undefined) this.draftText = last;
    },
    async stop(): Promise<void> {
      await interrupt(this.tab).catch((error) => void (this.notice = noticeOf(error)));
    },
    // How it ends comes with the stream.
    async cancelReading(id: string): Promise<void> {
      await cancelReading(this.tab, id).catch((error) => void (this.notice = noticeOf(error)));
    },
    async startNew(): Promise<void> {
      try {
        await startNew(this.tab);
      } catch (error) {
        this.notice = noticeOf(error);
        return;
      }
      forgetSession(window);
      this.$patch((state) => Object.assign(state, { items: [], pending: [], answering: {}, problem: null, notice: null, earlier: false }));
    },
    // The card stays until the server's answered event for it; the page never answers for the person.
    async answer(request: string, answer: Answer): Promise<void> {
      if (request in this.answering) return;
      this.answering[request] = answer;
      this.cardNotice = null;
      try {
        await answerApproval(this.tab, request, answer);
      } catch (error) {
        delete this.answering[request];
        this.answerRefused(request, error);
      }
    },
    answerRefused(request: string, error: unknown): void {
      // A closed stream or an interrupt settled it first.
      if (error instanceof Refusal && error.code === "404") {
        this.pending = this.pending.filter((card) => card.request !== request);
        this.notice = "This request was already settled.";
        return;
      }
      this.cardNotice = { request, text: noticeOf(error) };
    },
    // The server's session event moves the grant; a refusal leaves it where it was.
    async bind(draft: string | null): Promise<void> {
      if (this.choosing) return;
      this.choosing = true;
      try {
        await this.scoped(draft);
      } catch (error) {
        this.scopeNotice = noticeOf(error);
      } finally {
        this.choosing = false;
      }
    },
    // Hand to agent and Take back have no CLI command: the console names them as the webapp's own.
    async scoped(draft: string | null): Promise<void> {
      const what = draft === null ? "Take back" : `Hand ${draft} to the agent`;
      this.scopeNotice = null;
      try {
        useConsoleStore().webapp(what, consoleText(await chooseScope(this.tab, draft)));
      } catch (error) {
        useConsoleStore().webapp(what, writeProblem(error), true);
        throw error;
      }
    },
    // A bind whose refusal the caller shows in its own place, as a genre card's dialog does.
    async claim(draft: string): Promise<Refusal | null> {
      try {
        await this.scoped(draft);
        return null;
      } catch (error) {
        return error as Refusal;
      }
    },
    async rollBack(): Promise<boolean> {
      if (this.rolling) return false;
      this.rolling = true;
      this.rollbackNotice = null;
      try {
        useConsoleStore().webapp("Roll back", consoleText(await rollBack(this.tab)));
        return true;
      } catch (error) {
        useConsoleStore().webapp("Roll back", writeProblem(error), true);
        this.rollbackNotice = noticeOf(error);
        return false;
      } finally {
        this.rolling = false;
      }
    },
    async tryAgain(): Promise<void> {
      // A fatal error leaves the session refusing prompts until a new conversation.
      if (this.session) {
        if (this.control.controller === null) await this.attach();
        return this.startNew();
      }
      this.problem = null;
      await this.attach();
    },
  },
});
