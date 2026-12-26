import { settle } from "./landing-dom";

export const MENU = "[data-handle-menu]";

export function offered(): string[] {
  return [...document.querySelectorAll(`${MENU}[data-state="open"] button`)].map((found) => found.textContent!.trim());
}

export async function pressAt(target: Element, type: string, x: number, init: PointerEventInit = {}): Promise<Event> {
  const event = new PointerEvent(type, { clientX: x, clientY: 200, pointerId: 7, buttons: type === "pointerup" ? 0 : 1, bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  await settle();
  return event;
}

export async function pressHandle(target: Element, path: readonly number[] = [500], init: PointerEventInit = {}): Promise<void> {
  await pressAt(target, "pointerdown", path[0]!, init);
  for (const x of path.slice(1)) await pressAt(target, "pointermove", x, init);
  await pressAt(target, "pointerup", path.at(-1)!, init);
}

export async function pick(label: string): Promise<void> {
  [...document.querySelectorAll<HTMLButtonElement>(`${MENU}[data-state="open"] button`)].find((found) => found.textContent!.trim() === label)!.click();
  await settle();
}

export async function escape(): Promise<void> {
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  await settle();
}
