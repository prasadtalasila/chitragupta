# #1529: rank tier 3's shortlist locally, from vectors fetched once per scan

Status: **built.** Closed by PR #1531 (9.28.1). Two changes on the way:
paging ends on an empty page (#583), so a source with rows costs two
`get`s, and the "about 1 s per cited source" doc line was kept.

> **For agentic workers:** REQUIRED SUB-SKILL: use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `overlap_chroma.shortlist()` stops issuing one filtered
`collection.query` per cited source per section, with identical output.

**Architecture:** `align_draft` already holds one `Scope` per scan.
`Scope` gains a dict of per-source vectors. `shortlist` fetches a
source's vectors with one paged `collection.get(..., include=["embeddings"])`
on first need, then ranks each section against the cached arrays with
NumPy, by nearest squared L2 distance.

**Tech stack:** Python, chromadb 1.5.x, NumPy (arrives with the `enrich`
extra; imported inside the function, never at module top).

**Spec:** issue #1529; the owner approved the design in conversation on
2026-12-19. There is no separate design file.

**Written for:** whoever builds it. **Assumed:** the checkout's
`DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` are read first.
**Not covered here:** the 80 s source re-encoding (#1528's open question),
thread pools (measured at under 1 s of benefit, Chroma documents no
thread-safety), and support's speed-up (not filed).

## Global constraints

- **Output identical.** Same sources, same order, same cap, for every input
  the old code accepted. A citekey with no chunk ranks last. A tie keeps
  input order (`sorted` is stable and `best` is filled in citekey order).
- **Distance is squared L2**, Chroma's default for this collection
  (`configuration.hnsw.space == 'l2'`, `metadata is None`). Computed
  directly, never assuming unit norm.
- **#954 stays true:** no source can take another's slot, because each
  source is ranked on its own best chunk.
- **Cache lives for one scan** in memory only, keyed by citekey.
- PATCH: version 9.28.0 to **9.28.1**, no release, no roadmap row.
- 100% line and branch coverage. Comments only for critical constraints,
  none in tests. No citekey is generated or guessed anywhere.
- `overlap_chroma.py` imports no numpy at module level.

## Review focus

1. A section whose text chunks to nothing: no crash, citekeys come back in
   input order, capped, and no `get` is issued.
2. A source with no chunks: ranked last, and cached as empty so a later
   section does not `get` it again.
3. A source with more chunks than `chroma_paging.PAGE_SIZE`: every page is
   read, none skipped.
4. `get` returns embeddings as a NumPy array in chromadb 1.x and as lists
   in the test fake: both must rank the same.
5. Two sources at the same distance: input order wins, as before.

## Files

- Modify `chitragupta/core/overlap_chroma.py`: `shortlist`, new
  `source_vectors`.
- Modify `chitragupta/core/review/overlap_embed_scope.py`: `Scope` field.
- Modify `chitragupta/core/review/overlap_embed.py:84`: pass the cache.
- Modify `tests/core/review/test_overlap_embed.py`: `ChunkCollection.get`,
  rewritten `TestShortlist`.
- Modify `tests/core/corpus/test_enrich_real_libraries.py`: real-Chroma
  parity test.
- Modify `pyproject.toml` (version), `docs/PERFORMANCE.md`,
  `docs/PLAGIARISM.md`.

### Task 1: `source_vectors` and the local-rank `shortlist`

**Interfaces:**

- Produces: `source_vectors(collection, citekey: str) -> Any`, an
  `(n_chunks, dim)` float64 NumPy array, shape `(0, 0)` when the source has
  no chunks. `shortlist(collection, embedder, citekeys: list[str],
  text: str, limit: int, vectors: dict[str, Any] | None = None) -> list[str]`;
  `vectors=None` uses a fresh dict, so existing callers and tests keep
  working.

- [ ] **Step 1: extend the fake.** Add
  `ChunkCollection.get(self, where, include, limit, offset)` to
  `tests/core/review/test_overlap_embed.py`. It records the call in
  `self.gets` and returns `{"ids", "embeddings"}` for the one citekey in
  `where`, sliced by `offset`/`limit`. `self.chunks[citekey]` is now a list
  of 1-D vectors (a float `d` in the old tests becomes `[d]`, with the
  fake's embedder encoding every section chunk as `[0.0]`, so squared L2
  equals `d**2` and the ordering is unchanged).
- [ ] **Step 2: write the failing tests** in `TestShortlist`, replacing the
  query-shape assertions:
  - `test_the_section_is_encoded_once_however_many_sources_it_cites`: one
    `encode_lists` call, and `collection.queries == []`.
  - `test_each_source_is_fetched_once_across_sections`: two `shortlist`
    calls sharing one `vectors` dict give `len(collection.gets) == 3` for
    three sources.
  - `test_an_empty_section_ranks_nothing_and_fetches_nothing` (review 1).
  - `test_a_source_with_no_chunks_is_cached_as_empty` (review 2).
  - `test_every_page_of_a_large_source_is_read` with
    `monkeypatch.setattr(chroma_paging, "PAGE_SIZE", 2)` and five chunks
    (review 3).
  - `test_equal_distances_keep_input_order` (review 5).
  - Keep the 300-case random test, the cap test, the dominance test and
    the single-citekey test unchanged in intent.
- [ ] **Step 3: run** the `Shortlist` tests in
  `tests/core/review/test_overlap_embed.py`.
  Expected: FAIL (`vectors` argument and `get` use missing).
- [ ] **Step 4: implement** `source_vectors` in `overlap_chroma.py`: loop
  `collection.get(where={"citekey": citekey}, include=["embeddings"],
  limit=chroma_paging.PAGE_SIZE, offset=offset)`, advancing `offset` by
  the rows returned (the #583 rule, copied from `all_rows`), stop on an
  empty page, `np.asarray(..., dtype=np.float64)` of the concatenation.
  Then `shortlist`: guard `len(citekeys) <= 1` first (unchanged); encode
  the section; return `citekeys[:limit]` when it has no chunks (review 1,
  checked after the single-citekey guard so the old return shape holds);
  per citekey, `vectors.setdefault`-style fetch; best distance is
  `min(||q||² + ||v||² − 2 q·vᵀ)` over all pairs, skipping empty arrays.
  Rewrite the docstring: drop "~5.5 ms a query" and the "one query per
  citekey" sentence, keep "chunks carry no page, so ranking documents is
  all this can honestly answer", and say the local rank keeps #954's point.
- [ ] **Step 5: run** the same command. Expected: PASS.
- [ ] **Step 6: run** `pytest tests/core/review -q -n 4` and
  `ruff check chitragupta tests`. Expected: PASS and clean.
- [ ] **Step 7: commit** with the message "Rank the tier-3 shortlist
  from vectors fetched once, not one query per source (#1529)".

### Task 2: one cache per scan, and the real-library parity test

**Interfaces:**

- Consumes: Task 1's `shortlist(..., vectors=...)`.
- Produces: `Scope.source_vectors: dict[str, Any]`, default empty.

- [ ] **Step 1: write the failing test** in `test_overlap_embed.py`:
  `test_align_draft_fetches_each_source_once_across_sections` builds a
  `Scope` with `ChunkCollection`, two sections citing the same three
  sources, runs `align_draft`, and asserts `len(collection.gets) == 3` and
  `collection.queries == []`.
- [ ] **Step 2: run it.** Expected: FAIL (six gets).
- [ ] **Step 3: implement.** Add `source_vectors: dict[str, Any] =
  field(default_factory=dict)` as the last field of `Scope` (existing
  positional constructions stay valid); pass `scope.source_vectors` as
  `vectors=` in `align_draft`.
- [ ] **Step 4: parity test against real Chroma** in
  `tests/core/corpus/test_enrich_real_libraries.py`
  (`test_the_local_rank_matches_chromas_own_query`): build a persistent
  collection with 12 random 8-D vectors over 4 citekeys, run the new
  `shortlist` and the old query loop (inlined in the test as the
  reference) for 20 random section vectors, and assert equal lists. Add
  `"embeddings"` handling is unnecessary: `get` is already in the
  `TestTheFakesStillMatchTheRealApi` parametrisation, with `limit`/`offset`.
- [ ] **Step 5: run** both test files with the `.venv-full` interpreter.
  Expected: PASS.
- [ ] **Step 6: commit** `Keep each source's vectors for the whole scan (#1529)`.

### Task 3: docs, version, gate

- [ ] **Step 1: bump** `version` in `pyproject.toml` to `9.28.1` and refresh
  `uv.lock` the way `DEVELOPER-AGENTS.md` says.
- [ ] **Step 2: update the docs** from the 2026-12-19 measurements, stating
  host, GPU, chromadb 1.5.9, the two drafts and that the old runs varied
  (115–155 s):
  - `docs/PERFORMANCE.md:348` and `docs/PLAGIARISM.md:169,729`: the
    "1.0–1.5 s per distinct citekey" line is replaced. Shortlist now
    **2.8 s** (111 sources) and **5.0 s** (174 sources), about 0.03 s per
    source; whole scans 98–102 s and 180–184 s, against 194 s and
    289–331 s before.
  - the "~1.5 GB" peak line: say what the cache adds, **about 0.25 MB per
    cited source (27 MB and 44 MB here)**, peak RSS 1.3–1.4% higher. The
    absolute RSS figures measured here (2.4 and 3.1 GB) differ from the
    1.5 GB in the doc, so report them with their drafts rather than
    overwrite the old row; flag the mismatch in the PR.
- [ ] **Step 3: run the gate:** `python scripts/check_local.py` (or the
  command `DEVELOPER-AGENTS.md` names) and
  `python scripts/check_version_bump.py --offline`. Expected: pass.
- [ ] **Step 4: record the outcome** in this file's `Status:` line with
  the PR number, and commit.
- [ ] **Step 5: open the PR** (body per the repo's PR template, PATCH, no
  AI co-author trailer beyond what the owner's rule allows), wait for CI,
  then merge with `scripts/merge_pr.py` per the standing auto-merge rule.
  No release.

## Self-review

Spec coverage: batched fetch (Task 1), per-scan cache (Task 2), exact
ranking and tie rule (Task 1, parity test in Task 2), docstring and docs
(Tasks 1 and 3), PATCH (Task 3). Not done on purpose: disk cache, thread
pool, source re-encoding.
