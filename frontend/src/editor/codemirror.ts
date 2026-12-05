import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { markdown } from "@codemirror/lang-markdown";
import { StreamLanguage } from "@codemirror/language";
import { stex } from "@codemirror/legacy-modes/mode/stex";
import { lintGutter, setDiagnostics } from "@codemirror/lint";
import { EditorState } from "@codemirror/state";
import { EditorView, keymap, lineNumbers } from "@codemirror/view";

import type { Finding, Mode } from "./findings";

export interface Editor {
  text(): string;
  replace(text: string): void;
  show(findings: readonly Finding[]): void;
  goto(line: number): void;
  destroy(): void;
}

// Loaded only when the editor opens. Its runtime styles carry this page load's nonce, so the CSP admits them and
// nothing else; the content element carries the browser's own spell checker.
export function createEditor(parent: HTMLElement, doc: string, mode: Mode, nonce: string | undefined, onChange: () => void): Editor {
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc,
      extensions: [
        lineNumbers(),
        history(),
        keymap.of([...defaultKeymap, ...historyKeymap]),
        mode === "latex" ? StreamLanguage.define(stex) : markdown(),
        EditorView.lineWrapping,
        EditorView.contentAttributes.of({ spellcheck: "true", "aria-label": "Draft text" }),
        EditorView.updateListener.of((update) => update.docChanged && onChange()),
        lintGutter(),
        ...(nonce ? [EditorView.cspNonce.of(nonce)] : []),
      ],
    }),
  });
  const lineAt = (line: number) => view.state.doc.line(Math.min(Math.max(line, 1), view.state.doc.lines));
  return {
    text: () => view.state.doc.toString(),
    replace: (text) => view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } }),
    show(findings) {
      const diagnostics = findings.map((found) => {
        const line = lineAt(found.line);
        return { from: line.from, to: line.to, severity: found.severity, message: found.message, source: found.source };
      });
      view.dispatch(setDiagnostics(view.state, diagnostics));
    },
    goto(line) {
      const at = lineAt(line).from;
      view.dispatch({ selection: { anchor: at }, scrollIntoView: true });
      view.focus();
    },
    destroy: () => view.destroy(),
  };
}
