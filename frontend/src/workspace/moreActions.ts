export interface MenuAction {
  id: string;
  label: string;
  // The name of the row's own menu that holds this action and those after it.
  heading?: string;
  mark?: { icon: string; words: string } | null;
  pressed?: boolean;
  disabled?: boolean;
  title?: string;
  note?: string | null;
  // An action without one opens the menu's form.
  run?: () => void;
}
