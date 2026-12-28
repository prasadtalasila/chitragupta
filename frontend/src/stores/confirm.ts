import { defineStore } from "pinia";
import { markRaw } from "vue";

import type { Body } from "@/api/authored";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { ConfirmPayload } from "@/api/generated/api/confirm";
import { loadProblem } from "@/api/problems";
import { readItem, storageOf, writeItem } from "@/lib/storage";

export const OFFLINE = "The server is not answering.";
export const PAUSE = 300;

export interface ConfirmField {
  name: string;
  label: string;
  required: boolean;
  // A per-browser convenience: the value last typed, offered next time.
  remember?: string;
  // Drawn as a text area, for a paragraph.
  multiline?: boolean;
  // Offered when nothing was typed or remembered, as the person's own start.
  start?: string;
  // Values offered as buttons under the box.
  suggest?: readonly string[];
}

export interface ConfirmFlag {
  name: string;
  label: string;
}

export interface ConfirmOptions {
  action: string;
  field?: ConfirmField;
  // A tick box, unticked to begin with: the body holds its key only while ticked.
  flag?: ConfirmFlag;
  // The body key the confirmation's choices fill, none ticked to begin with.
  choose?: string;
  // False for a run whose result shows elsewhere: the console logs it without opening.
  open?: boolean;
  // Asks before its required field is filled: the server may have something to say first.
  early?: boolean;
  // Whose it is, for a page that must tell its own from another's.
  by?: string | symbol;
}

interface Pending extends ConfirmOptions {
  route: string;
  settle: (result: AuthoredResult | null) => void;
  fail: (error: unknown) => void;
}

function filled(body: Body, field: ConfirmField | undefined): Body {
  if (!field || field.name in body) return body;
  const kept = field.remember ? readItem(storageOf(window, "localStorage"), field.remember) : null;
  const value = kept || field.start;
  return value ? { ...body, [field.name]: value } : body;
}

// One confirmation at a time: what the dialog shows is the server's answer for exactly the body it holds.
export const useConfirmStore = defineStore("confirm", {
  state: () => ({
    pending: null as Pending | null,
    body: {} as Body,
    confirmation: null as ConfirmPayload | null,
    // The last one, whose title and button stay while the next is asked for.
    last: null as ConfirmPayload | null,
    problem: null as string | null,
    asking: false,
    sending: false,
    timer: null as ReturnType<typeof setTimeout> | null,
  }),
  getters: {
    missing: (state): boolean => {
      const field = state.pending?.field;
      return Boolean(field?.required && !state.body[field.name]);
    },
  },
  actions: {
    open(route: string, body: Body, options: ConfirmOptions): Promise<AuthoredResult | null> {
      this.pending?.settle(null);
      return new Promise((settle, fail) => {
        this.pending = markRaw({ ...options, route, settle, fail });
        this.body = filled({ ...body, ...(options.choose ? { [options.choose]: [] } : {}) }, options.field);
        this.last = null;
        void this.ask();
      });
    },
    async ask(): Promise<void> {
      this.confirmation = null;
      this.problem = null;
      this.asking = false;
      const { body, pending } = this;
      if (this.missing && !pending!.early) return;
      const sent = JSON.stringify(body);
      // Another dialog may have opened since, for the same body.
      const current = () => this.pending === pending && JSON.stringify(this.body) === sent;
      this.asking = true;
      try {
        // Loaded here, not at import: the shell reads this store on every screen, and the validators are large.
        const { askConfirm } = await import("@/api/authored");
        const found = await askConfirm(pending!.route, body);
        if (current()) this.confirmation = this.last = found;
      } catch (error) {
        if (current()) this.problem = loadProblem(error, "list") ?? OFFLINE;
      } finally {
        if (current()) this.asking = false;
      }
    },
    later(): void {
      this.confirmation = null;
      if (this.timer !== null) clearTimeout(this.timer);
      this.timer = setTimeout(() => {
        this.timer = null;
        void this.ask();
      }, PAUSE);
    },
    type(value: string): void {
      const field = this.pending!.field!;
      const body = { ...this.body };
      if (value) body[field.name] = value;
      else delete body[field.name];
      this.body = body;
      if (field.remember) writeItem(storageOf(window, "localStorage"), field.remember, value);
      this.later();
    },
    mark(on: boolean): void {
      const { name } = this.pending!.flag!;
      const body = { ...this.body };
      if (on) body[name] = true;
      else delete body[name];
      this.body = body;
      void this.ask();
    },
    toggle(choice: string): void {
      const key = this.pending!.choose!;
      const chosen = this.body[key] as string[];
      this.body = { ...this.body, [key]: chosen.includes(choice) ? chosen.filter((found) => found !== choice) : [...chosen, choice] };
      void this.ask();
    },
    close(): Pending | null {
      const pending = this.pending;
      if (this.timer !== null) clearTimeout(this.timer);
      this.$reset();
      return pending;
    },
    cancel(): void {
      this.close()?.settle(null);
    },
    async go(): Promise<void> {
      if (!this.confirmation || this.confirmation.blocked || this.asking || this.sending) return;
      this.sending = true;
      const { body, confirmation } = this;
      const pending = this.close()!;
      try {
        const { postAuthored } = await import("@/api/authored");
        pending.settle(await postAuthored(pending.route, body, confirmation.expect));
      } catch (error) {
        pending.fail(error);
      }
    },
  },
});
