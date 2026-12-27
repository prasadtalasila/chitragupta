export function reasonOf(control: Element): string | null {
  const line = document.getElementById(control.getAttribute("aria-describedby") ?? "");
  return line?.textContent!.replace(/\s+/g, " ").trim() ?? null;
}
