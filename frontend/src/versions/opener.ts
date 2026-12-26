// Reka gives focus back only to its own trigger; these dialogs are opened by a plain button.
export function useOpener() {
  let from: HTMLElement | null = null;
  return {
    opened(): void {
      from = document.activeElement as HTMLElement;
    },
    // Not from a dialog opened next, which may already have focus.
    closed(event: Event): void {
      event.preventDefault();
      const at = document.activeElement;
      if (at === document.body || (event.target as Element).contains(at)) from!.focus();
    },
  };
}
