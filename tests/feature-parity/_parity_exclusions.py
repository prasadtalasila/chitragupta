from _parity_cases import JobCase, NoRoute, Only

NOT_IN_A_RUNNING_WEBAPP = "the server refuses to start outside a project, so there is none yet"

NO_ROUTE: dict[int, NoRoute] = {
    **{
        number: NoRoute("SETUP_MODE", "`webapp --setup` shows every setting; the webapp does not")
        for number in (166, 167)
    },
    **{
        number: NoRoute("CLI_ONLY", "configuration is changed only by setup mode or a terminal")
        for number in (168, 169)
    },
    87: NoRoute("CLI_ONLY", f"it scaffolds a project, and {NOT_IN_A_RUNNING_WEBAPP}"),
    88: NoRoute("CLI_ONLY", f"its dry run shows a scaffold, and {NOT_IN_A_RUNNING_WEBAPP}"),
    90: NoRoute("CLI_ONLY", "it changes the interpreter the server itself runs in"),
    97: NoRoute("CLI_ONLY", "it starts the webapp, which is already running"),
    109: NoRoute(
        "AGENT",
        "a harness session runs it, and the webapp marks its own agent runs at each turn end",
        proof=(
            "tests/webapp/agent/test_session_tokens.py::test_a_turn_end_with_a_draft_bound_marks_it"
        ),
    ),
    136: NoRoute(
        "AGENT",
        "an agent hands its comments over, and the page shows what the command printed",
        proof="tests/webapp/agent/test_feedback_event.py::"
        "test_an_agent_that_runs_the_command_puts_its_comments_beside_the_draft",
    ),
    114: NoRoute("FIELD", "style_like", shows=113),
    21: NoRoute("PREVIEW", "the confirmation of row 22's write lists what it removes", shows=22),
    31: NoRoute("PREVIEW", "the confirmation of row 32's write lists what it overwrites", shows=32),
    111: NoRoute(
        "PREVIEW", "the confirmation of row 112's write lists what it overwrites", shows=112
    ),
    46: NoRoute(
        "PREVIEW", "the confirmation of row 47's write shows the outline it seeds", shows=47
    ),
    157: NoRoute("PREVIEW", "the confirmation of row 158's write shows both headings", shows=158),
    159: NoRoute("PREVIEW", "the confirmation of row 160's write shows the pick's line", shows=160),
    144: NoRoute("PREVIEW", "the Send dialog lists the lines row 145 would add", shows=145),
}

SAVE_PROOF = "tests/webapp/test_webapp_draft_text.py::test_a_save_is_written_as_sent_and_gated"
SUMMARY_PROOF = (
    "tests/webapp/agent/test_summary.py::test_the_agent_gets_the_prompt_and_the_page_one_line"
)
REWRITE_PROOF = (
    "tests/webapp/agent/test_rewrite.py::test_the_agent_gets_the_prompt_and_the_page_one_line"
)
SCOPE_PROOF = (
    "tests/webapp/agent/test_draft_binding.py::"
    "test_binding_a_draft_again_reuses_its_first_snapshot_and_inline_runs_in_place"
)
ROLLBACK_PROOF = (
    "tests/webapp/agent/test_draft_gate.py::test_a_rollback_restores_the_bind_snapshot_and_gates_it"
)
DOSSIER_TESTS = "tests/webapp/test_webapp_dossier_file.py::"
DOSSIER_READ_PROOF = (
    DOSSIER_TESTS + "test_a_dossier_file_is_read_with_the_fingerprint_a_save_must_carry"
)
DOSSIER_LIST_PROOF = (
    DOSSIER_TESTS + "test_a_dossiers_files_are_listed_in_order_the_humans_own_editable"
)
DOSSIER_SAVE_PROOF = DOSSIER_TESTS + "test_a_save_is_written_as_sent_and_snapshotted_first"
KEEP_PROOF = "tests/webapp/test_webapp_skeleton.py::test_two_clicks_keep_one_snapshot"
CARRY_TESTS = "tests/webapp/test_webapp_carry.py::"
UNDO_PROOF = (
    CARRY_TESTS + "test_a_move_then_undo_restores_both_drafts_and_dossiers_and_removes_what_it_made"
)
FIGURE_PROOF = (
    "tests/webapp/test_webapp_draft_figure.py::test_an_image_beside_the_draft_is_served_as_its_type"
)
CARD_TESTS = "tests/webapp/test_profile_cards_routes.py::"
CARD_SAVE_PROOF = CARD_TESTS + "test_a_save_writes_the_text_as_sent"
CARD_PROBLEMS_PROOF = CARD_TESTS + "test_the_problems_of_text_not_saved_come_with_their_lines"
CONVERSATION = "the agent's conversation: what the agent runs meets the approval policy"

WEBAPP_ONLY: dict[tuple[str, str], Only] = {
    ("GET", "/api/status"): Only("SUPPORT", "the top bar's project name and version"),
    ("GET", "/api/output"): Only("SUPPORT", "downloads a file a write route produced"),
    ("POST", "/api/review/stop"): Only(
        "SUPPORT", "stops a check the page queued, which a terminal does with Ctrl-C"
    ),
    ("GET", "/api/review/files"): Only(
        "SUPPORT", "the paths of a draft's review reports, which a terminal shows with ls"
    ),
    ("GET", "/api/review/index"): Only(
        "SUPPORT", "how many review reports each draft has, which a terminal shows with ls"
    ),
    ("GET", "/api/draft/rendered"): Only(
        "SUPPORT",
        "a draft's rendered files and which are older than it, which a terminal shows with ls -l",
    ),
    ("GET", "/api/draft/rendered/markdown"): Only(
        "SUPPORT", "a draft's rendered Markdown with its math.md spans as equations, for the viewer"
    ),
    ("GET", "/api/corpus/discover/graph"): Only(
        "SUPPORT", "the whole topic graph the topic view draws, which no CLI leaf prints"
    ),
    ("GET", "/api/jobs/current"): Only("SUPPORT", "the running job, which a terminal watches"),
    ("GET", "/api/jobs/{job_id}/events"): Only("SUPPORT", "a job's lines, which a terminal prints"),
    ("POST", "/api/jobs/{job_id}/cancel"): Only("SUPPORT", "a job's Ctrl-C"),
    ("POST", "/api/confirm"): Only("SUPPORT", "a tier-4 write's confirmation; writes nothing"),
    ("POST", "/api/agent/session"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/prompt"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/summary"): Only(
        "SESSION",
        "asks the agent for a summary; `draft query run --prompt` prints the same prompt",
        SUMMARY_PROOF,
    ),
    ("POST", "/api/agent/rewrite"): Only(
        "SESSION",
        "asks the agent to rewrite selected words; a terminal asks for it in words, through the "
        "section-feedback skill",
        REWRITE_PROOF,
    ),
    ("POST", "/api/agent/rewrite/refine"): Only(
        "SESSION", "a follow-up on a rewrite, which a terminal types in the conversation"
    ),
    ("POST", "/api/agent/rewrite/state"): Only(
        "SESSION", "where the rewrites a page holds are; a terminal's are in the conversation"
    ),
    ("POST", "/api/agent/rewrite/forget"): Only(
        "SESSION", "drops a rewrite a person rejected, of which nothing is on disk"
    ),
    ("POST", "/api/agent/approval"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/interrupt"): Only("SESSION", CONVERSATION),
    ("POST", "/api/agent/reading/cancel"): Only("SESSION", CONVERSATION),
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
    ("POST", "/api/review/feedback/place"): Only(
        "SUPPORT", "where the comments a page holds now are; a terminal holds none"
    ),
    ("POST", "/api/draft/style/live"): Only(
        "EDITOR",
        "text not saved yet, checked as it is typed; `draft style` checks the saved file",
    ),
    ("GET", "/api/draft/dossier/file"): Only(
        "EDITOR",
        "a dossier file the human writes, which a terminal opens in an editor",
        DOSSIER_READ_PROOF,
    ),
    ("GET", "/api/draft/dossier/files"): Only(
        "EDITOR", "a dossier's file list, which a terminal shows with ls", DOSSIER_LIST_PROOF
    ),
    ("POST", "/api/draft/dossier/skeleton/keep"): Only(
        "EDITOR",
        "the author's skeleton kept before the request to expand it is filled in; in a terminal "
        "`draft dossier stage` keeps the same one",
        KEEP_PROOF,
    ),
    ("POST", "/api/draft/dossier/backups/upload"): Only(
        "SUPPORT",
        "brings a backup file from the author's computer into the project folder; in a terminal "
        "`draft dossier restore` takes a file at any path",
        "tests/webapp/test_webapp_backup_upload.py::test_a_backup_is_kept_under_its_name",
    ),
    ("POST", "/api/draft/dossier/file"): Only(
        "EDITOR", "a dossier file saved, as an editor saves it", DOSSIER_SAVE_PROOF
    ),
    ("GET", "/api/draft/query/state"): Only(
        "SUPPORT", "whether semantic search works here; the command refuses with the same reason"
    ),
    ("POST", "/api/draft/query/copy"): Only(
        "SUPPORT",
        "the text of results not saved yet; `draft query show --copy` prints a saved query's",
    ),
    ("GET", "/api/draft/carry/targets"): Only(
        "SUPPORT", "the drafts a carry could go into, which a terminal finds with ls"
    ),
    ("GET", "/api/draft/carry/list"): Only(
        "SUPPORT", "the carry records in a draft's dossier, which a terminal shows with ls"
    ),
    ("POST", "/api/draft/carry/undo"): Only(
        "EDITOR",
        "a carry undone from its record, as an editor's undo; no command rolls a carry back",
        UNDO_PROOF,
    ),
    ("GET", "/api/paper/figure"): Only(
        "SUPPORT",
        "an image of a paper, which a terminal opens from the path `draft figures` prints",
    ),
    ("GET", "/api/paper/pdf"): Only(
        "SUPPORT", "a paper's PDF, which a terminal opens from the path `corpus pdf` prints"
    ),
    ("POST", "/api/profile/card/save"): Only(
        "EDITOR", "a card saved, as an editor saves it, after a check", CARD_SAVE_PROOF
    ),
    ("POST", "/api/profile/card/problems"): Only(
        "SUPPORT",
        "the problems of card text not saved yet, which the card editor lists; "
        "`profile card check` reads a saved card",
        CARD_PROBLEMS_PROOF,
    ),
    ("GET", "/api/draft/figure"): Only(
        "EDITOR", "an image a draft references, which a terminal opens in a viewer", FIGURE_PROOF
    ),
}

JOB_CASES = (
    JobCase(1, "/api/corpus/sync", {}),
    JobCase(2, "/api/corpus/sync", {"reparse": True, "confirmed": ["reparse"]}),
    JobCase(3, "/api/corpus/sync", {"remove_stale": True, "confirmed": ["remove_stale"]}),
    JobCase(86, "/api/enrich", {}),
    JobCase(
        132, "/api/draft/book/assemble", {"book": "content/drafts/twin-basics", "confirmed": True}
    ),
)
