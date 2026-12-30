import type {
  AgentEvent,
  AnsweredEvent,
  ApprovalEvent,
  ClosedEvent,
  FeedbackEvent,
  GateEvent,
  ModelsEvent,
  ReadingEvent,
  RefusalEvent,
  RewriteEvent,
  RollbackEvent,
  SessionEvent,
  SummaryEvent,
  TurnEndEvent,
} from "@/api/generated/webapp/agent-event";

export type Answer = ApprovalEvent["answers"][number];

interface Base {
  key: number;
  agent: string | null;
}

export interface CommandResult {
  ok: boolean;
  output: string;
  truncated: boolean;
}

export type Item = Base &
  (
    | { kind: "prompt"; turn: number; text: string }
    | { kind: "text"; text: string; open: boolean }
    | { kind: "command"; call: string; tool: string; subject: string; result: CommandResult | null }
    | { kind: "refusal"; subject: string; message: string; by: RefusalEvent["by"] }
    | { kind: "answered"; text: string }
    | { kind: "end"; stop: TurnEndEvent["stop"] }
    | { kind: "error"; message: string }
    | { kind: "scope"; draft: string | null }
    | { kind: "gate"; gate: GateEvent }
    | { kind: "rollback"; rollback: RollbackEvent }
  );

export interface Conversation {
  session: SessionEvent | null;
  // What the agent offers; null until it says, and for good when it offers nothing.
  models: ModelsEvent | null;
  items: Item[];
  // Approval events in arrival order; the card shows the first.
  pending: ApprovalEvent[];
  // The answer this page sent per request, until the server's answered event.
  answering: Record<string, Answer>;
  lastSeq: number;
  running: boolean;
  // A subagent runs on past its parent's turn: Stop still reaches it.
  background: boolean;
  problem: string | null;
  closed: ClosedEvent["why"] | null;
  // An agent's comments not yet taken by the editor of the draft they are on.
  feedback: FeedbackEvent[];
  // What the agent said of the rewrites asked for, not yet taken by the editor of the draft they are on.
  rewrites: RewriteEvent[];
  // Each summary asked for, by its id, as last told.
  summaries: Record<string, SummaryEvent>;
  // Each read-through heard of, by its id, as last told.
  readings: Record<string, ReadingEvent>;
}

type Of<K extends AgentEvent["kind"]> = Extract<AgentEvent, { kind: K }>;
type Handlers = { [K in AgentEvent["kind"]]: (state: Conversation, event: Of<K>) => void };

export function emptyConversation(): Conversation {
  return { session: null, models: null, items: [], pending: [], answering: {}, lastSeq: 0, running: false, background: false, problem: null, closed: null, feedback: [], rewrites: [], summaries: {}, readings: {} };
}

function base(event: AgentEvent): Base {
  return { key: event.seq, agent: event.agent };
}

// A gate arrives whenever its check ends, so text still streaming when it lands keeps going above it.
function streamingText(state: Conversation, agent: string | null): Extract<Item, { kind: "text" }> | undefined {
  const last = state.items.findLast((item) => item.agent === agent && item.kind !== "gate");
  return last?.kind === "text" && last.open ? last : undefined;
}

function closeText(state: Conversation): void {
  for (const item of state.items) if (item.kind === "text") item.open = false;
}

const ALLOWED: Readonly<Partial<Record<Answer, string>>> = {
  once: "You allowed this once.",
  draft: "You allowed this for the draft.",
  conversation: "You allowed this for the rest of the conversation.",
};

// A deny that the person did not send is followed by a refusal that says who refused.
function answerLine(sent: Answer | undefined, verdict: AnsweredEvent["verdict"]): string | null {
  if (verdict === "allow") return (sent && ALLOWED[sent]) ?? "Allowed.";
  return sent === "deny" ? "You denied this." : null;
}

function dropCards(state: Conversation): void {
  state.pending = [];
  state.answering = {};
}

// A conversation's id is null until its first turn names it, and a scope change mid-turn says it before turn_end.
function sameConversation(previous: SessionEvent, event: SessionEvent): boolean {
  return previous.session_id === null || previous.session_id === event.session_id;
}

// Said once per change within one conversation; going back to reading only is not said in an empty one.
function scopeLine(state: Conversation, previous: SessionEvent, event: SessionEvent): void {
  if (previous.scope === event.scope) return;
  const draft = event.binding?.draft ?? null;
  if (draft !== null || state.items.length) state.items.push({ ...base(event), kind: "scope", draft });
}

export const READING_LOST = "The conversation ended during the reading. The report under Review › Checks says whether anything was saved.";
export const LOST = "The conversation ended before the summary was finished.";

// Said once: how a reading ended is no news to a page that did not hear it begin, as one loaded since.
function toldReading(state: Conversation, event: ReadingEvent): void {
  if (event.says !== null && !(event.id in state.readings)) return;
  for (const one of Object.values(state.readings)) if (one.draft === event.draft && one.says !== null) delete state.readings[one.id];
  state.readings[event.id] = event;
}

// Nobody will finish these: the process writing them, or the stream that would say so, is gone.
function loseWork(state: Conversation): void {
  for (const summary of Object.values(state.summaries)) if (summary.state === "writing") Object.assign(summary, { state: "failed", why: LOST });
  for (const reading of Object.values(state.readings)) if (reading.says === null) state.readings[reading.id] = { ...reading, state: "failed", says: READING_LOST };
}

const HANDLERS: Handlers = {
  session(state, event) {
    const previous = state.session;
    const same = previous !== null && sameConversation(previous, event);
    if (previous && !same) {
      state.items = [];
      dropCards(state);
    }
    // Each process numbers its events from 1, so a new one's session event comes in below.
    // Its cards went with the old process; the new one replays any it holds.
    if (event.seq <= state.lastSeq) {
      state.lastSeq = event.seq;
      dropCards(state);
      loseWork(state);
    } else if (same) scopeLine(state, previous, event);
    state.session = event;
    state.running = event.state === "running";
    state.background = event.background;
    state.closed = null;
  },
  models(state, event) {
    state.models = event;
  },
  prompt(state, event) {
    state.running = true;
    const held = state.items.some((item) => item.kind === "prompt" && item.turn === event.turn && item.text === event.text);
    if (!held) state.items.push({ ...base(event), kind: "prompt", turn: event.turn, text: event.text });
  },
  text(state, event) {
    const last = streamingText(state, event.agent);
    if (last) last.text += event.delta;
    else state.items.push({ ...base(event), kind: "text", text: event.delta, open: true });
  },
  command(state, event) {
    state.items.push({ ...base(event), kind: "command", call: event.call, tool: event.tool, subject: event.subject, result: null });
  },
  result(state, event) {
    const command = state.items.findLast((item) => item.kind === "command" && item.call === event.call);
    if (command?.kind === "command") command.result = { ok: event.ok, output: event.output, truncated: event.truncated };
  },
  // The later approval for a request wins: a sign-off whose digest moved is asked again.
  approval(state, event) {
    const at = state.pending.findIndex((card) => card.request === event.request);
    if (at === -1) state.pending.push(event);
    else state.pending[at] = event;
  },
  answered(state, event) {
    const at = state.pending.findIndex((card) => card.request === event.request);
    if (at === -1) return;
    state.pending.splice(at, 1);
    const line = answerLine(state.answering[event.request], event.verdict);
    delete state.answering[event.request];
    if (line !== null) state.items.push({ ...base(event), kind: "answered", text: line });
  },
  refusal(state, event) {
    state.items.push({ ...base(event), kind: "refusal", subject: event.subject, message: event.message, by: event.by });
  },
  turn_end(state, event) {
    closeText(state);
    state.items.push({ ...base(event), kind: "end", stop: event.stop });
    state.running = false;
    if (state.session && event.session_id) {
      state.session.session_id = event.session_id;
      state.session.resume = event.resume;
    }
  },
  error(state, event) {
    state.items.push({ ...base(event), kind: "error", message: event.message });
    if (!event.fatal) return;
    state.problem = event.message;
    state.running = false;
  },
  // The session event is not sent again after a gate, so its mark follows the latest gate of the bound draft.
  gate(state, event) {
    state.items.push({ ...base(event), kind: "gate", gate: event });
    const binding = state.session?.binding;
    if (binding?.draft === event.draft) binding.gate = event.ok ? "pass" : "fail";
  },
  rollback(state, event) {
    state.items.push({ ...base(event), kind: "rollback", rollback: event });
  },
  feedback(state, event) {
    state.feedback.push(event);
  },
  summary(state, event) {
    state.summaries[event.id] = event;
  },
  rewrite(state, event) {
    state.rewrites.push(event);
  },
  reading: toldReading,
  closed(state, event) {
    state.closed = event.why;
    loseWork(state);
  },
};

// A replay after a reconnect repeats seqs below the fresh session event's; each is applied once.
export function applyEvent(state: Conversation, event: AgentEvent): boolean {
  if (event.kind !== "session") {
    if (event.seq <= state.lastSeq) return false;
    state.lastSeq = event.seq;
  }
  (HANDLERS[event.kind] as (state: Conversation, event: AgentEvent) => void)(state, event);
  return true;
}
