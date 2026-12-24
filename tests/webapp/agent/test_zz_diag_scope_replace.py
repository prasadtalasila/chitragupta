import traceback

from chitragupta.webapp.agent.scope_files import ScopeDirectory


def test_diag_scope_bind_many_times(tmp_path):
    directory = ScopeDirectory(tmp_path)
    found = directory.new_file()
    errors = []
    for n in range(3000):
        try:
            found.bind(None if n % 2 else "content/drafts/x.md")
        except OSError:
            errors.append(traceback.format_exc(limit=3))
    assert not errors, f"DIAG {len(errors)} of 3000 binds failed; first:\n{errors[0]}"
