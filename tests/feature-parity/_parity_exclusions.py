from _parity_cases import JobCase, NoRoute, Only

from chitragupta.webapp._routes import (
    book_authored,
    draft_authored,
    project_authored,
    retrieve_authored,
    style_authored,
)

NOT_IN_A_RUNNING_WEBAPP = "the server refuses to start outside a project, so there is none yet"

NO_ROUTE: dict[int, NoRoute] = {
    87: NoRoute("CLI_ONLY", f"it scaffolds a project, and {NOT_IN_A_RUNNING_WEBAPP}"),
    88: NoRoute("CLI_ONLY", f"its dry run shows a scaffold, and {NOT_IN_A_RUNNING_WEBAPP}"),
    90: NoRoute("CLI_ONLY", "it changes the interpreter the server itself runs in"),
    97: NoRoute("CLI_ONLY", "it starts the webapp, which is already running"),
    6: NoRoute("POSTPONED", "the topic view is postponed", "#1277"),
    8: NoRoute("POSTPONED", "the topic view is postponed", "#1277"),
    9: NoRoute("POSTPONED", "the topic view is postponed", "#1277"),
    21: NoRoute("PREVIEW", "the confirmation of row 22's write lists what it removes", shows=22),
    31: NoRoute("PREVIEW", "the confirmation of row 32's write lists what it overwrites", shows=32),
    46: NoRoute(
        "PREVIEW", "the confirmation of row 47's write shows the outline it seeds", shows=47
    ),
}

SAVE_PROOF = "tests/webapp/test_webapp_draft_text.py::test_a_save_is_written_as_sent_and_gated"
SCOPE_PROOF = (
    "tests/webapp/agent/test_draft_binding.py::"
    "test_binding_a_draft_again_reuses_its_first_snapshot_and_inline_runs_in_place"
)
ROLLBACK_PROOF = (
    "tests/webapp/agent/test_draft_gate.py::test_a_rollback_restores_the_bind_snapshot_and_gates_it"
)
CONVERSATION = "the agent's conversation: what the agent runs meets the approval policy"

WEBAPP_ONLY: dict[tuple[str, str], Only] = {
    ("GET", "/api/status"): Only("SUPPORT", "the top bar's project name and version"),
    ("GET", "/api/output"): Only("SUPPORT", "downloads a file a write route produced"),
    ("GET", "/api/jobs/current"): Only("SUPPORT", "the running job, which a terminal watches"),
    ("GET", "/api/jobs/{job_id}/events"): Only("SUPPORT", "a job's lines, which a terminal prints"),
    ("POST", "/api/jobs/{job_id}/cancel"): Only("SUPPORT", "a job's Ctrl-C"),
    ("POST", "/api/confirm"): Only("SUPPORT", "a tier-4 write's confirmation; writes nothing"),
    ("POST", "/api/agent/session"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/prompt"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/approval"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/interrupt"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/new"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/scope"): Only(
        "SESSION", "a person binds a draft; it writes the scope file", SCOPE_PROOF
    ),
    ("POST", "/api/agent/rollback"): Only(
        "SESSION", "restores the snapshot the webapp took at the bind", ROLLBACK_PROOF
    ),
    ("GET", "/api/draft/text"): Only(
        "EDITOR", "a draft's text, which a terminal opens in an editor"
    ),
    ("POST", "/api/draft/text"): Only(
        "EDITOR", "a draft saved, as an editor saves it, then gated", SAVE_PROOF
    ),
}

JOB_CASES = (
    JobCase(1, "/api/corpus/sync", {}),
    JobCase(2, "/api/corpus/sync", {"reparse": True, "confirmed": ["reparse"]}),
    JobCase(3, "/api/corpus/sync", {"remove_stale": True, "confirmed": ["remove_stale"]}),
    JobCase(86, "/api/enrich", {}),
)

AUTHORED_MODULES = (
    draft_authored,
    book_authored,
    retrieve_authored,
    project_authored,
    style_authored,
)
UNCONVERTED: dict[int, tuple[str, str]] = {
    route.row: ("POST", route.path) for module in AUTHORED_MODULES for route in module.ROUTES
}
