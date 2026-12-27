import json
from pathlib import Path

from tests.cli._refusal import refusal_in


def _tree(root):
    found = {}
    for path in sorted(root.rglob("*")):
        if ".sqlite" in path.name:
            continue
        saved = path.name.startswith("drafts-before-restore-")  # their times differ
        body = path.read_bytes() if path.is_file() else None
        found[path.relative_to(root).as_posix()] = b"" if saved else body
    return found


class Written:
    def __init__(self, root: Path):
        self.root = root
        self.before = _tree(root)
        self.after_text = None

    def between(self):
        self.after_text = _tree(self.root)
        for name in sorted(set(self.after_text) - set(self.before), reverse=True):
            path = self.root / name
            if path.is_dir():
                path.rmdir()
            else:
                path.unlink()
        for name, body in self.before.items():
            if body is None:
                (self.root / name).mkdir(exist_ok=True)
            elif self.after_text.get(name) != body:
                (self.root / name).write_bytes(body)

    def changed(self):
        assert _tree(self.root) == self.after_text
        return sorted(
            name for name, body in self.after_text.items() if self.before.get(name) != body
        )


def assert_refusal_twin(main, argv, capsys, written, verb, reason, exit_code):
    capsys.readouterr()
    text_code = main(argv)
    text = capsys.readouterr()
    written.between()
    json_code = main([*argv, "--json"])
    captured = capsys.readouterr()
    assert json_code == text_code == exit_code
    document = refusal_in(captured.out, verb, reason, exit_code)
    assert captured.err == text.out + text.err
    assert captured.err.rstrip("\n").endswith(document["refusal"]["message"])
    assert captured.out == json.dumps(document, indent=2) + "\n"
    written.changed()
    return document, text
