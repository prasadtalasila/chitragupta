export interface MenuAction {
  id: string;
  label: string;
  mark?: { icon: string; words: string } | null;
  pressed?: boolean;
  disabled?: boolean;
  note?: string | null;
  // An action without one opens the menu's form.
  run?: () => void;
}
