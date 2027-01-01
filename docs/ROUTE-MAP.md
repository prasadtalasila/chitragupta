# 🌐 Commands and webapp routes

Status: **reference.**

For someone changing chitragupta: a feature goes into both the command
line and the webapp, and this table shows where each one is.

## 🌐 Where each command lives in the webapp

Each command and mode, with its route in the webapp or the reason it has
none. A test renders this table from the parity census in
`tests/feature-parity/`, and fails when the two differ. The page's
buttons and the routes they post are listed in
`frontend/src/workspace/catalogue.ts` (a draft's steps),
`frontend/src/corpus/views.ts` (the Corpus screen),
`frontend/src/book/rows.ts` and `frontend/src/actions/actions.ts` (the
Book screen).

| Command | What it writes | In the webapp |
| --- | --- | --- |
| `corpus sync` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus sync --reparse` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus sync --remove-stale` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus ledger` | nothing | `GET /api/corpus/ledger` |
| `corpus topics` | nothing | `GET /api/corpus/topics` |
| `corpus discover` | nothing | `GET /api/corpus/discover` |
| `corpus discover --out` | a regenerable output | `POST /api/corpus/discover/out` |
| `draft gate` | nothing | `GET /api/draft/gate` |
| `draft dossier init` | authored content, after a confirmation | `POST /api/draft/dossier/init`, `POST /api/draft/dossier/figure-conventions` |
| `draft dossier init --outline` | authored content, after a confirmation | `POST /api/draft/dossier/init/outline` |
| `draft dossier status` | nothing | `GET /api/draft/dossier/status` |
| `draft dossier mark-revision` | authored content, after a confirmation | `POST /api/draft/dossier/mark-revision` |
| `draft dossier apply-renames` | authored content, after a confirmation | `POST /api/draft/dossier/apply-renames` |
| `draft dossier snapshot` | authored content, after a confirmation | `POST /api/draft/dossier/snapshot` |
| `draft dossier versions` | nothing | `GET /api/draft/dossier/versions` |
| `draft dossier stamp` | authored content, after a confirmation | `POST /api/draft/dossier/stamp` |
| `draft dossier sections` | nothing | `GET /api/draft/dossier/sections` |
| `draft dossier sections --write` | a regenerable output | `POST /api/draft/dossier/sections/write` |
| `draft dossier prune` | nothing | shown as the confirmation of `draft dossier prune --apply` |
| `draft dossier prune --apply` | authored content, after a confirmation | `POST /api/draft/dossier/prune/apply` |
| `draft dossier outline` | nothing | `GET /api/draft/dossier/outline` |
| `draft dossier brief` | nothing | `GET /api/draft/dossier/brief` |
| `draft dossier set-language` | authored content, after a confirmation | `POST /api/draft/dossier/set-language` |
| `draft dossier acronyms-suggest` | nothing | `GET /api/draft/dossier/acronyms-suggest` |
| `draft dossier acronyms-suggest --apply` | authored content, after a confirmation | `POST /api/draft/dossier/acronyms-suggest/apply` |
| `draft dossier check-evidence` | nothing | `GET /api/draft/dossier/check-evidence` |
| `draft dossier list` | nothing | `GET /api/draft/dossier/list` |
| `draft dossier export` | a regenerable output | `POST /api/draft/dossier/export` |
| `draft dossier restore` | nothing | shown as the confirmation of `draft dossier restore --force` |
| `draft dossier restore --force` | authored content, after a confirmation | `POST /api/draft/dossier/restore/force` |
| `draft retrieve search` | nothing | `GET /api/draft/retrieve/search` |
| `draft retrieve search --log` | authored content, after a confirmation | `POST /api/draft/retrieve/search/log` |
| `draft retrieve evidence` | nothing | `GET /api/draft/retrieve/evidence` |
| `draft retrieve evidence --log` | authored content, after a confirmation | `POST /api/draft/retrieve/evidence/log` |
| `draft references` | authored content, after a confirmation | `POST /api/draft/references` |
| `draft evidence` | a regenerable output | `POST /api/draft/evidence` |
| `draft render` | a regenerable output | `POST /api/draft/render` |
| `draft style` | nothing | `GET /api/draft/style` |
| `draft spec init` | authored content, after a confirmation | `POST /api/draft/spec/init` |
| `draft spec show` | nothing | `GET /api/draft/spec/show` |
| `draft spec sign` | authored content, after a confirmation | `POST /api/draft/spec/sign` |
| `draft spec status` | nothing | `GET /api/draft/spec/status` |
| `draft spec align` | nothing | `GET /api/draft/spec/align` |
| `draft spec seed --dry-run` | nothing | shown as the confirmation of `draft spec seed` |
| `draft spec seed` | authored content, after a confirmation | `POST /api/draft/spec/seed` |
| `draft unit contract` | nothing | `GET /api/draft/unit/contract` |
| `draft unit accept` | authored content, after a confirmation | `POST /api/draft/unit/accept` |
| `draft unit status` | nothing | `GET /api/draft/unit/status` |
| `draft registry build` | a regenerable output | `POST /api/draft/registry/build` |
| `draft registry build --glossary --notation --index --solutions` | a regenerable output | `POST /api/draft/registry/build/back-matter` |
| `draft registry index` | a regenerable output | `POST /api/draft/registry/index` |
| `draft registry check` | nothing | `GET /api/draft/registry/check` |
| `draft registry excerpt` | nothing | `GET /api/draft/registry/excerpt` |
| `draft tldr write` | authored content, after a confirmation | `POST /api/draft/tldr/write` |
| `draft tldr show` | nothing | `GET /api/draft/tldr/show` |
| `draft figures` | nothing | `GET /api/draft/figures` |
| `draft diff` | a regenerable output | `POST /api/draft/diff` |
| `draft diff --format` | a regenerable output | `POST /api/draft/diff/redline` |
| `review provenance` | a regenerable output | `GET /api/review/provenance`, `POST /api/review/provenance`, `POST /api/review/provenance/recheck` |
| `review verbatim overlap` | nothing | `GET /api/review/verbatim/overlap` |
| `review verbatim scan` | nothing | `GET /api/review/verbatim/scan` |
| `review verbatim scan --write` | a regenerable output | `POST /api/review/verbatim/scan/write`, `POST /api/review/verbatim/refile` |
| `review verbatim recheck` | nothing | `GET /api/review/verbatim/recheck` |
| `review verbatim locate` | nothing | `GET /api/review/verbatim/locate` |
| `review coverage` | nothing | `GET /api/review/coverage` |
| `review coverage --write` | a regenerable output | `POST /api/review/coverage/write` |
| `review synthesis` | nothing | `GET /api/review/synthesis` |
| `review synthesis --write` | a regenerable output | `POST /api/review/synthesis/write` |
| `review figure` | nothing | `GET /api/review/figure` |
| `review figure --write` | a regenerable output | `POST /api/review/figure/write` |
| `review uncited` | nothing | `GET /api/review/uncited` |
| `review uncited --write` | a regenerable output | `POST /api/review/uncited/write`, `POST /api/review/uncited/refile` |
| `review quotation` | nothing | `GET /api/review/quotation` |
| `review quotation --write` | a regenerable output | `POST /api/review/quotation/write` |
| `review support` | nothing | `GET /api/review/support` |
| `review support --write` | a regenerable output | `POST /api/review/support/write` |
| `review union` | nothing | `GET /api/review/union` |
| `review union --write` | a regenerable output | `POST /api/review/union/write` |
| `review agenda` | a regenerable output | `GET /api/review/agenda`, `POST /api/review/agenda` |
| `review agenda --baseline` | a regenerable output | `POST /api/review/agenda/baseline` |
| `review agenda --accept` | authored content, after a confirmation | `POST /api/review/agenda/accept` |
| `review digest` | a regenerable output | `GET /api/review/digest`, `POST /api/review/digest` |
| `review digest --baseline` | a regenerable output | `POST /api/review/digest/baseline` |
| `enrich` | the corpus, as a job | `POST /api/enrich` |
| `init` | -- | CLI only: it scaffolds a project, and the server refuses to start outside a project, so there is none yet |
| `init --dry-run` | -- | CLI only: its dry run shows a scaffold, and the server refuses to start outside a project, so there is none yet |
| `doctor` | nothing | `GET /api/doctor` |
| `install` | -- | CLI only: it changes the interpreter the server itself runs in |
| `figure sync` | authored content, after a confirmation | `POST /api/figure/sync/write` |
| `figure sync --check` | nothing | `GET /api/figure/sync/check` |
| `figure new` | authored content, after a confirmation | `POST /api/figure/new` |
| `figure look` | a regenerable output | `POST /api/figure/look` |
| `figure look --draft` | a regenerable output | `POST /api/figure/look/draft` |
| `figure check` | nothing | `GET /api/figure/check` |
| `webapp` | -- | CLI only: it starts the webapp, which is already running |
| `draft dossier skeleton` | authored content, after a confirmation | `POST /api/draft/dossier/skeleton` |
| `draft dossier style` | nothing | `GET /api/draft/dossier/style` |
| `draft dossier style --from` | authored content, after a confirmation | `POST /api/draft/dossier/style/from` |
| `draft style-notes write` | authored content, after a confirmation | `POST /api/draft/style-notes/write` |
| `draft style-notes show` | nothing | `GET /api/draft/style-notes/show` |
| `draft dossier init --style-from` | authored content, after a confirmation | `POST /api/draft/dossier/init/style` |
| `draft paper` | nothing | `GET /api/paper`, `GET /api/draft/paper` |
| `draft dossier pick` | nothing | `GET /api/draft/dossier/pick-targets` |
| `draft dossier pick --apply` | authored content, after a confirmation | `POST /api/draft/dossier/pick` |
| `draft dossier discover` | nothing | `GET /api/draft/dossier/discover` |
| `review activity` | nothing | `GET /api/review/activity` |
| `draft tokens mark` | authored content, after a confirmation | agent only: a harness session runs it, and the webapp marks its own agent runs at each turn end |
| `draft tokens show` | nothing | `GET /api/draft/tokens/show` |
| `draft dossier rollback` | nothing | shown as the confirmation of `draft dossier rollback --force` |
| `draft dossier rollback --force` | authored content, after a confirmation | `POST /api/draft/dossier/rollback/force` |
| `draft dossier init --title` | authored content, after a confirmation | `POST /api/draft/dossier/init/draft` |
| `draft dossier init --style-like` | authored content, after a confirmation | sent as `style_like` in the route of `draft dossier init --title` |
| `draft style fix` | authored content, after a confirmation | `POST /api/draft/style/fix` |
| `draft style dismiss` | authored content, after a confirmation | `POST /api/draft/style/dismiss` |
| `draft style restore` | authored content, after a confirmation | `POST /api/draft/style/restore` |
| `draft carry` | nothing | `POST /api/draft/carry/plan` |
| `draft carry --apply` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `draft carry --apply --move` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `review authorship` | nothing | `GET /api/review/authorship` |
| `review authorship --write` | a regenerable output | `POST /api/review/authorship/write` |
| `review agenda --unaccept` | authored content, after a confirmation | `POST /api/review/agenda/unaccept` |
| `review sources` | nothing | `GET /api/review/sources` |
| `review candidates` | nothing | `GET /api/review/candidates` |
| `review coverage --reject` | authored content, after a confirmation | `POST /api/review/coverage/reject` |
| `review coverage --unreject` | authored content, after a confirmation | `POST /api/review/coverage/unreject` |
| `review uncited-cards` | nothing | `GET /api/review/uncited-cards` |
| `draft carry --apply --add-to-spec` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `draft spec write` | authored content, after a confirmation | `POST /api/draft/spec/write` |
| `draft unit accept-many` | authored content, after a confirmation | `POST /api/draft/unit/accept-many` |
| `draft book assemble` | a regenerable output | `POST /api/draft/book/assemble` |
| `draft book status` | nothing | `GET /api/draft/book/status` |
| `corpus citations` | nothing | `GET /api/corpus/citations` |
| `review verbatim-cards` | nothing | `GET /api/review/verbatim-cards` |
| `review feedback` | authored content, after a confirmation | agent only: an agent hands its comments over, and the page shows what the command printed |
| `draft dossier declare-author` | authored content, after a confirmation | `POST /api/draft/dossier/declare-author` |
| `draft query run` | nothing | `GET /api/draft/query/run` |
| `draft query run --save` | authored content, after a confirmation | `POST /api/draft/query/save` |
| `draft query list` | nothing | `GET /api/draft/query/list` |
| `draft query show` | nothing | `GET /api/draft/query/show` |
| `draft query summary` | authored content, after a confirmation | `POST /api/draft/query/save` |
| `draft query delete` | authored content, after a confirmation | `POST /api/draft/query/delete` |
| `draft query send` | nothing | shown as the confirmation of `draft query send --apply` |
| `draft query send --apply` | authored content, after a confirmation | `POST /api/draft/query/send` |
| `draft actions list` | nothing | `GET /api/draft/actions/list` |
| `draft actions save` | authored content, at once | `POST /api/draft/actions/save` |
| `draft actions delete` | authored content, at once | `POST /api/draft/actions/delete` |
| `draft preferences list` | nothing | `GET /api/draft/preferences/list` |
| `draft preferences accept` | authored content, at once | `POST /api/draft/preferences/accept` |
| `draft preferences decline` | authored content, at once | `POST /api/draft/preferences/decline` |
| `draft preferences remove` | authored content, at once | `POST /api/draft/preferences/remove` |
| `draft dossier points` | nothing | `GET /api/draft/dossier/points` |
| `draft dossier points --settle` | authored content, after a confirmation | `POST /api/draft/dossier/points/settle` |
| `draft dossier stage` | authored content, after a confirmation | `POST /api/draft/dossier/stage` |
| `draft dossier init --skeleton` | authored content, after a confirmation | `POST /api/draft/dossier/init/skeleton` |
| `draft dossier rename-heading` | nothing | shown as the confirmation of `draft dossier rename-heading --apply` |
| `draft dossier rename-heading --apply` | authored content, after a confirmation | `POST /api/draft/dossier/rename-heading/apply` |
| `draft dossier drop-pick` | nothing | shown as the confirmation of `draft dossier drop-pick --apply` |
| `draft dossier drop-pick --apply` | authored content, after a confirmation | `POST /api/draft/dossier/drop-pick/apply` |
| `draft dossier backups` | nothing | `GET /api/draft/dossier/backups` |
| `review results` | nothing | `GET /api/review/results` |
| `figure list` | nothing | `GET /api/figure/list` |
| `draft dossier upkeep` | nothing | `GET /api/draft/dossier/upkeep` |
| `corpus pdf` | nothing | `GET /api/corpus/pdf` |
| `config list` | nothing | setup mode only: `webapp --setup` shows every setting; the webapp does not |
| `config get` | nothing | setup mode only: `webapp --setup` shows every setting; the webapp does not |
| `config set` | -- | CLI only: configuration is changed only by setup mode or a terminal |
| `config wizard` | -- | CLI only: configuration is changed only by setup mode or a terminal |
| `profile card list` | nothing | `GET /api/profile/card/list` |
| `profile card show` | nothing | `GET /api/profile/card/show` |
| `profile card check` | nothing | `GET /api/profile/card/check` |
| `profile card copy` | authored content, after a confirmation | `POST /api/profile/card/copy` |
| `profile card delete` | authored content, after a confirmation | `POST /api/profile/card/delete` |
| `review reader` | a regenerable output | `GET /api/review/reader`, `GET /api/review/reader/brief` |
| `review reader --knows --forgets` | authored content, after a confirmation | `POST /api/review/reader/knows`, `POST /api/review/reader/forgets` |
| `draft dossier set-card` | authored content, after a confirmation | `POST /api/draft/dossier/set-card` |
| `draft style suggest` | nothing | `GET /api/draft/style/suggest` |
| `draft style words` | nothing | `GET /api/draft/style/words` |
| `draft style add-word` | authored content, after a confirmation | `POST /api/draft/style/add-word` |
| `draft style remove-word` | authored content, after a confirmation | `POST /api/draft/style/remove-word` |
