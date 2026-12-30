// One event stream a store holds: attached, read, and attached again after a delay. What a lost stream means is each store's own.
export interface StreamControl {
  controller: AbortController | null;
  timer: ReturnType<typeof setTimeout> | null;
  attempt: number;
}

type Reader<Message> = (receive: (message: Message) => void) => Promise<void>;

export function detach(control: StreamControl): void {
  control.controller?.abort();
  control.controller = null;
  if (control.timer !== null) clearTimeout(control.timer);
  control.timer = null;
}

export async function attach<Message>(
  control: StreamControl,
  open: (signal: AbortSignal) => Promise<Reader<Message>>,
  pump: (read: Reader<Message>, controller: AbortController) => Promise<void>,
  lost: (controller: AbortController, error: unknown) => void,
): Promise<void> {
  detach(control);
  const controller = new AbortController();
  control.controller = controller;
  let read: Reader<Message>;
  try {
    read = await open(controller.signal);
  } catch (error) {
    return lost(controller, error);
  }
  void pump(read, controller);
}

export async function pump<Message>(read: Reader<Message>, receive: (message: Message) => void, lost: (error: unknown) => void): Promise<void> {
  try {
    await read(receive);
  } catch (error) {
    return lost(error);
  }
  lost(null);
}

// Whether the stream that ended is the one held, which is then let go; one replaced or detached ends quietly.
export function wasHeld(control: StreamControl, controller: AbortController): boolean {
  if (controller !== control.controller) return false;
  control.controller = null;
  return true;
}

export function attachLater(control: StreamControl, delay: (attempt: number) => number, attachAgain: () => void): void {
  const wait = delay(control.attempt);
  control.attempt += 1;
  control.timer = setTimeout(attachAgain, wait);
}
