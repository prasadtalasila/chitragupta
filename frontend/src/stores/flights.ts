// One read at a time per key. An ask made while a read is out may follow a change that read missed, so it is
// answered by one more read, begun once that one lands; every ask made meanwhile shares it.
export class Flights {
  private running = new Map<string, Promise<void>>();
  private queued = new Map<string, Promise<void>>();

  ask(key: string, read: () => Promise<void>): Promise<void> {
    const running = this.running.get(key);
    if (running) return this.queued.get(key) ?? this.queue(key, running, read);
    const flight = read().finally(() => this.running.delete(key));
    this.running.set(key, flight);
    return flight;
  }

  // For an ask that follows no change, such as a page mounting again as the layout settles.
  join(key: string, read: () => Promise<void>): Promise<void> {
    return this.running.get(key) ?? this.ask(key, read);
  }

  private queue(key: string, running: Promise<void>, read: () => Promise<void>): Promise<void> {
    // Whether that read answered or failed: its failure is its own asker's, never a later one's.
    const next = running.catch(() => undefined).then(() => {
      this.queued.delete(key);
      return this.ask(key, read);
    });
    this.queued.set(key, next);
    return next;
  }
}
