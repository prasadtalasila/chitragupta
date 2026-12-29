import functools
import json
import random
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from chitragupta.core.markup import _braced_keys
from chitragupta.core.draft import citation_gate, references
from tests.conftest import REPO_ROOT

ROOT = REPO_ROOT
PANDOC = shutil.which("pandoc")
needs_pandoc = pytest.mark.skipif(PANDOC is None, reason="pandoc not installed")


@functools.cache
def _pandoc_version() -> tuple[int, ...]:
    if PANDOC is None:
        return ()
    first = subprocess.run(
        [PANDOC, "--version"], capture_output=True, text=True, check=True, encoding="utf-8"
    ).stdout.split()[1]
    return tuple(int(part) for part in first.split("."))


RECORDED = (3, 6)


def assert_agrees_with_pandoc(gate: set[str], text: str) -> None:
    resolved = pandoc_citation_ids(text)
    if _pandoc_version() >= RECORDED:
        assert gate == resolved, text
    else:
        assert resolved <= gate, text


def pandoc_citation_ids(text: str) -> set[str]:
    result = subprocess.run(
        [PANDOC, "-f", "markdown", "-t", "json"],
        input=text,
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    )
    found: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            if node.get("t") == "Cite":
                found.update(citation["citationId"] for citation in node["c"][0])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(result.stdout))
    return found


def gate_ids(text: str) -> set[str]:
    return {key for _, key in citation_gate.extract_citekeys(text)}


FRAGMENTS = [
    (
        "Shown by @{brace.one} and [@{brace_two}] and [@bare_one].",
        {"brace.one", "bare_one", "brace_two"},
    ),
    ("[@{multi_a}; @{multi_b}] and -@{suppressed.c}.", {"suppressed.c", "multi_a", "multi_b"}),
    ("@{nest{ed}key} @{} @{has space} @{}tail", {"", "nest{ed}key"}),
    ("```\n@fence_in\n```\n@fence_after", {"fence_after"}),
    ("~~~ {.python}\n@tilde_in\n~~~\n@tilde_after", {"tilde_after"}),
    ("````\n```\n@long_in\n````\n@long_after", {"long_after"}),
    ("```\n@info_in\n```python\n@info_in2\n```\n@info_after", {"info_after"}),
    ("```python\n@unclosed_fence\n", {"unclosed_fence"}),
    ("Before\n```\n@interrupt_in\n```\n@interrupt_after", {"interrupt_after"}),
    ("Before\n~~~\n@tilde_lazy\n~~~\n@tilde_lazy2", {"tilde_lazy2", "tilde_lazy"}),
    ("``` bash -c ``` runs @span_after", {"span_after"}),
    (
        "<!--\nTODO e.g.\n```\n-->\n\nSee [@comment_after] and @comment_after2.",
        {"comment_after2", "comment_after"},
    ),
    ("text <!-- [@comment_hidden] --> after [@comment_visible]", {"comment_visible"}),
    ("Text <!--\n```\n--> more @comment_lazy", {"comment_lazy"}),
    ("<!-- unclosed\n@comment_unclosed", {"comment_unclosed"}),
    ("a <!-- spans\n\nb @comment_blank --> c @comment_tail", {"comment_tail"}),
    (
        "<!-->@after_empty_comment --> and <!--->@after_empty2 -->",
        {"after_empty_comment", "after_empty2"},
    ),
    ("    @indented_top", set()),
    ("para\n    @lazy_continuation", {"lazy_continuation"}),
    ("1. Install it:\n\n    ```python\n    @list_fence\n    ```\n", set()),
    ("> ```\n> @quote_fence\n> ```\n\n@quote_after", {"quote_after"}),
    ("- item\n\n      @list_code\n", set()),
    ("1. a\n2. b\n\n    @list_para", {"list_para"}),
    ("1. a\n\n   para\n\n       @list_deep_code", set()),
    ("- a\n  - b\n\n    ```\n    @nested_fence\n    ```\n", set()),
    ("> - a\n>\n>       @quote_list_code", set()),
    ("- a\n\n    > q\n    >\n    >     @list_quote_code", set()),
    ("* a\n\n\t@tab_in_item", {"tab_in_item"}),
    ("Term\n:   def\n\n    @definition_para", {"definition_para"}),
    ("(@) example\n\n    @example_para", {"example_para"}),
    ("@) example\n\n    @example_para2", {"example_para2"}),
    ("text\n- not a list\n\n    @after_fake_list", set()),
    ("-     wide\n\n      @wide_marker_code", set()),
    ("-   ---\n\n    @rule_then_code\n\n* * *\n\n    @rule_then_code2", set()),
    (
        "-----------\n First    row [@table_a]\n\n    Second  row [@table_b]\n"
        "-----------\n\n    @after_table",
        {"table_a", "table_b"},
    ),
    ("---\n\n```\n@between_rules\n```\n\n---\n", set()),
    ("a `` b ` @span_double `` d @span_double_after", {"span_double_after"}),
    ("a `x\n@span_multiline` b", set()),
    (
        "[t](http://x.org/@link_target) and [@link_text](http://x) and [u](and @link_spaced here)",
        {"link_text"},
    ),
    ("<http://x.org/@autolink> and @autolink_after", {"autolink_after"}),
    (
        '[label]: http://x/@refdef "title @refdef_title"\n\n[t][label] @refdef_after',
        {"refdef_after"},
    ),
    ("[@refdef_citation]: http://x", {"refdef_citation"}),
    (
        "[@bracket_cite](@bracket_target) and [^n](@after_footnote_ref)",
        {"bracket_cite", "after_footnote_ref"},
    ),
    ("<pre>\n@in_pre\n</pre>\n\n@pre_after", {"pre_after"}),
    ("<pre\n@open_tag_unclosed\n</pre>", {"open_tag_unclosed"}),
    ("<div>\n[@in_div]\n</div>", {"in_div"}),
    ("# Heading\n---\ntitle: x\n---\n\n    @yaml_not_after_heading", set()),
    ("---\n\n    @rule_then_blank_code", set()),
    ("---\ntitle: x\n\n@yaml_unclosed", {"yaml_unclosed"}),
    (
        "> quoted\n> more [@quote_cont]\nlazy [@quote_lazy]\n\n    @after_quote_code",
        {"quote_cont", "quote_lazy"},
    ),
    (
        "- item\n  continued [@item_cont]\nlazy [@item_lazy]\n\n    @after_item_para",
        {"item_cont", "item_lazy", "after_item_para"},
    ),
    ("\\```a`` @after_escaped_run", {"after_escaped_run"}),
    (
        "\\end{y} @stray_end and \\begin{a}\\begin{b}\\end{a} @after_mismatch",
        {"stray_end", "after_mismatch"},
    ),
    (
        "<!-- one --> @between_comments <!-- two --> @after_comments",
        {"between_comments", "after_comments"},
    ),
    ("[t](a\\)b) @after_escaped_paren", {"after_escaped_paren"}),
    (
        "-----\n row [@first_table]\n-----\n\nx\n\n-----\n row [@second_table]\n-----\n",
        {"first_table", "second_table"},
    ),
    (
        "\\begin{a}x\\end{a} @between_envs \\begin{b}y\\end{b} @after_envs",
        {"between_envs", "after_envs"},
    ),
    ("word) b [t](http://x/@stray_target) @after_stray_paren", {"after_stray_paren"}),
    (
        "---\ntitle: x\nnocite: |\n    @yaml_nocite\n---\n\n@yaml_after",
        {"yaml_nocite", "yaml_after"},
    ),
    (
        "Body[^n].\n\n[^n]: Note @footnote_first.\n\n    @footnote_para\n",
        {"footnote_para", "footnote_first"},
    ),
    (
        "pre-@k_hyphen, [pre-@k_bracket], x_@k_under, x%@k_pct and x+@k_plus",
        {"k_hyphen", "k_bracket", "k_under", "k_pct", "k_plus"},
    ),
    (
        'x*@k_star x~@k_tilde x/@k_slash x:@k_colon x#@k_hash )@k_paren "@k_quote x!@k_bang',
        {"k_star", "k_tilde", "k_slash", "k_colon", "k_hash", "k_paren", "k_quote", "k_bang"},
    ),
    ("x.@k_dot é@k_accent x²@k_super see@k_letter me@k_email.org", set()),
    (
        "\\@k_esc1 \\\\@k_esc2 \\\\\\@k_esc3 \\-@k_esc4 \\\\-@k_esc5",
        {"k_esc2", "k_esc4", "k_esc5"},
    ),
    ("\\.@k_escdot a\\.@k_escdot2 \\\\.@k_escdot3", {"k_escdot", "k_escdot2"}),
    (
        "x...@el_1 x....@el_2 x......@el_3 ..\\.@el_4 \\...@el_5 ...@el_6",
        {"el_1", "el_3", "el_4", "el_6"},
    ),
    ("[@url_a:/b] @url_c//d @url_e:/ @url_f/:g", {"url_a:/b", "url_c//d", "url_e:", "url_f"}),
    (
        "@日本_2021 and [@müller_2020] and [@p36ü] and @Ⅻ_roman",
        {"日本_2021", "müller_2020", "p36ü", "Ⅻ_roman"},
    ),
    ("@comb́ined and @²_digit", {"comb", "²_digit"}),
    ("@* and [@*k_wild]", {"*", "*k_wild"}),
    (
        "(@ex_a) An example.\n\nSee (@ex_a), @ex_a, -@ex_a and @{ex_a}, but [@ex_a]"
        " and [see @ex_a, p. 3] and @ex_a:more.",
        {"ex_a", "ex_a:more"},
    ),
    ("See (@ex_undef).", {"ex_undef"}),
    ("Text\n(@ex_lazy) is no list.\n\n@ex_lazy", {"ex_lazy"}),
    ("@ex_c) d\n\n@ex_d. d\n\n@ex_c @ex_d", set()),
    ("- a\n(@ex_e) lazy item\n\n@ex_e", set()),
    ("```\n(@ex_f) code\n```\n\n@ex_f", {"ex_f"}),
    ("<!--\n(@ex_g) c\n-->\n\n@ex_g", {"ex_g"}),
    ("- a\n  <!--\n  (@ex_h) c\n  -->\n\n@ex_h", {"ex_h"}),
    ("# (@ex_i) heading\n\n@ex_i", {"ex_i"}),
    ("(@é_ex) d\n\n@é_ex", set()),
    ("(@ex_j) d\n\n(@ex_jj) d\n\n[see \\] @ex_j] and [a [b] @ex_jj]", {"ex_j", "ex_jj"}),
    ("(@ex_k) d\n\nOne [para\n\n@ex_k] two", set()),
    ("Term\n\n:   (@ex_l) d\n\n> (@ex_m) d\n\n@ex_l @ex_m", set()),
    ("(@ul_a) x\n---\n\n@ul_a", {"ul_a"}),
    ("(@ul_b) x\n===\n\n@ul_b", {"ul_b"}),
    ("@ul_c. x\n-\n\n@ul_c", {"ul_c"}),
    ("- (@ul_d) x\n  ---\n\n@ul_d", {"ul_d"}),
    ("(@ul_e) x | y\n--- | ---\n1 | 2\n\n@ul_e", {"ul_e"}),
    ("(@br_a) item\n\n[see\n`code`\n@br_a]", {"br_a"}),
    ("(@br_b) item\n\n[see\n<!-- c -->\n@br_b]", {"br_b"}),
    ("(@br_c) item\n\n> [see\n> `code`\n> @br_c]", {"br_c"}),
]

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"

LIST_MARKERS_OUTSIDE_A_LIST = [
    (
        f"[^1]: A note citing the result of\n    @{OVERVIEW}.\n\nText per @{OVERVIEW} again.[^1]",
        {OVERVIEW},
    ),
    (f"Term\n: A definition from\n  @{OVERVIEW}.\n\nMore @{OVERVIEW}.", {OVERVIEW}),
    (f"[^1]: note\n@{SYNC}. lazy\n\nText[^1] @{SYNC}", {SYNC}),
    (f"Term\n: def\n@{SYNC}. lazy\n\n@{SYNC}", {SYNC}),
    (f"- a\n  @{FACTORY}. x\n\n@{FACTORY}", set()),
    (f"[^1]: - a\n    @{FACTORY}. b\n\nText[^1] @{FACTORY}", set()),
    (f"Term\n: - a\n  @{FACTORY}. b\n\n@{FACTORY}", set()),
    (f"- a\n\n  [^1]: note\n      @{ANOMALY}. b\n\nx[^1] @{ANOMALY}", set()),
    (f"[^1]: note\n    1. b\n\n          @{ANOMALY}\n\nx[^1]", set()),
    (f"Term\n: def\n  1. b\n\n         @{ANOMALY}\n", set()),
]

DEFINITION_CONTINUATIONS = [
    (f"Term\n: def\n\n     @{OVERVIEW} five\n", {OVERVIEW}),
    (f"Term\n: def\n\n      @{OVERVIEW} six\n", {OVERVIEW}),
    (f"Term\n\n: def\n\n      @{SYNC} loose six\n", {SYNC}),
    (f"Term\n~ def\n\n      @{FACTORY} tilde six\n", {FACTORY}),
    (f"Term\n: def\n\n        @{ANOMALY} eight\n", set()),
    (f"Term\n:   def\n\n      @{INTEROP} six\n", {INTEROP}),
    (f"Term\n:   def\n\n        @{INTEROP} eight\n", set()),
    (f"Term\n:    def\n\n         @{OVERVIEW} nine\n", set()),
    (f"Term\n: def\n      @{SYNC} lazy six\n", {SYNC}),
    (f"Term\n: def\n\n  - item\n\n    @{FACTORY} in item\n", {FACTORY}),
    (f"Term\n: def\n\n    - item\n\n      @{ANOMALY} in item\n", {ANOMALY}),
    (f"Term\n: def\n\n    - item\n\n          @{INTEROP} deep\n", set()),
    (f"Term\n: def\n\n      ```\n      @{OVERVIEW}\n      ```\n", set()),
    (f"Term\n: def\n\n\t@{SYNC} tab\n", {SYNC}),
    (f"Term\n: def\n\n\t\t@{FACTORY} two tabs\n", set()),
    (f"Term\n:     code first\n\n    @{ANOMALY} four\n", {ANOMALY}),
    (f"[ref]: http://x/@{OVERVIEW}\n: def\n", {OVERVIEW}),
    (f"[ref]: http://x/@{SYNC}\n\n: def\n", {SYNC}),
    (f"[ref]: http://x/@{FACTORY}\n~ def\n", {FACTORY}),
    (f"- [ref]: http://x/@{ANOMALY}\n  : def\n", {ANOMALY}),
    (f"a <!-- b\n: @{INTEROP} --> c\n", {INTEROP}),
    (f"`a\n: @{OVERVIEW}` b\n", {OVERVIEW}),
    (f"<pre>@{SYNC}</pre>\n: def\n", set()),
    (f"    @{FACTORY}\n: def\n", set()),
    (f"Term\n: def\n\n* Term\n  : def\n\n        @{ANOMALY} eight\n", set()),
    (f"Term\n: def\n\n* Term\n  : def\n\n      @{INTEROP} six\n", {INTEROP}),
    (f"Term\n: def\n\n* a\n\n      @{OVERVIEW} six\n", set()),
    (f"* Term\n  : def\n\n        @{SYNC} eight\n", {SYNC}),
]

UNMATCHED_BACKTICK_RUNS = [
    (f"Run ``` to open a fence, then `pip install @{OVERVIEW}` works.", {OVERVIEW}),
    (f"a ``` b `` c @{SYNC} `` d", {SYNC}),
    (f"a `` b ` c @{FACTORY} ` d", {FACTORY}),
    (f"a ``` b ` c @{ANOMALY} `` d", set()),
    (f"a ```` b ``` c `` @{INTEROP} ` d ` e", set()),
    (f"a ``` b `` c @{OVERVIEW} ` d `` e @{SYNC} ` f", {OVERVIEW}),
    (f"a \\``` b `` c @{FACTORY} `` d", {FACTORY}),
    (f"a ```\nb `` c @{ANOMALY} `` d", {ANOMALY}),
    (f"a ```` b `` c @{INTEROP} `` d", {INTEROP}),
]

SETEXT_HEADINGS = [
    (f"[ref]: http://x.y/@{OVERVIEW}\n----", {OVERVIEW}),
    (f"[ref]: http://x.y/@{SYNC}\n====\n\nx", {SYNC}),
    (f"[ref]: http://x.y/@{FACTORY}\n ----\n\nx", set()),
    (f"[ref]: http://x.y/@{ANOMALY}\n=-=\n\nx", set()),
    (f"    @{OVERVIEW}\n----", {OVERVIEW}),
    (f"    a\n    @{SYNC}\n----\n\nx", set()),
    (f"para\n\n    @{FACTORY}\n====\n\nx", {FACTORY}),
    (f">     @{ANOMALY}\n---\n\nx", {ANOMALY}),
    (f"1.     @{INTEROP}\n---\n\nx", {INTEROP}),
    (f"- a\n\n      @{OVERVIEW}\n  ---\n\nx", {OVERVIEW}),
    (f"`a\n---\n@{SYNC}` b", {SYNC}),
    (f"a <!-- b\n---\n@{FACTORY} --> c", {FACTORY}),
    (f"# h\n    @{ANOMALY}\n---\n", {ANOMALY}),
    (f"\t@{INTEROP}\n---\n", {INTEROP}),
    (f"    [t](http://x/@{OVERVIEW})\n---\n", set()),
    (f"- a\n---\n\n    @{SYNC}", {SYNC}),
    (f"<pre>\n---\n@{FACTORY}\n</pre>", set()),
    (f"    @{ANOMALY}\n---\n    @{INTEROP}\n---\n", {ANOMALY, INTEROP}),
    (f"```\nx\n```\n---\ntitle: x\n---\n\n    @{SYNC}", set()),
]

SIMPLE_TABLES = [
    (f"Name  Value\n----- -------\naa `c @{OVERVIEW}`", {OVERVIEW}),
    (f"Name  Value\n----- -------\naa    [t](http://x/@{SYNC})\n\nx", set()),
    (f"Name  Value\n----- -------\naa [t](http://x/@{FACTORY})\n\nx", {FACTORY}),
    (f"Name  Value\n----- -------\n\n    @{ANOMALY}", set()),
    (f"text\nName  Value\n----- -------\naa `c @{INTEROP}`\n\nx", set()),
    (
        f"Name  Value\n----- -------\naa `c @{OVERVIEW}`\n----- -------\n\n    @{SYNC}",
        {OVERVIEW},
    ),
    (f"Name  Value\n----- -------\naa <!-- c @{FACTORY} --> d\n\nx", {FACTORY}),
    (f"- Name  Value\n  ----- -------\n  aa `c @{INTEROP}`\n\nx", {INTEROP}),
    (f"> Name  Value\n> ----- -------\n> aa `c @{OVERVIEW}`\n\nx", {OVERVIEW}),
    (f"Name  Value\n    ----- -----\naa `c @{SYNC}`\n\nx", set()),
    (f"a | b\n--- | ---\n`x | @{FACTORY}` | 2\n\nx", set()),
    (f"@{INTEROP}  Value\n-------------------------- -------\naa    b\n\nx", {INTEROP}),
    (f"Name\n -----\n`a @{OVERVIEW}` b\n\nx", {OVERVIEW}),
    (f"Name  Value\n----- -------\ná b  `@{SYNC}`\n\nx", {SYNC}),
    (f"Name  Value\n----- -------\néééé `@{FACTORY}`\n\nx", {FACTORY}),
    (f"Name  Value\n----- -------\néééée`@{ANOMALY}`\n\nx", {ANOMALY}),
    (f"Name  Value\n----- -------\n日本 `c @{INTEROP}`\n\nx", {INTEROP}),
    (f"名前  Value\n----- -------\naa `c @{OVERVIEW}`\n\nx", {OVERVIEW}),
]

BROKEN_COMMENT_ENDS = [
    (f"a <!-- x -- > @{OVERVIEW} -->", {OVERVIEW}),
    (f"a <!-- @{SYNC} --!> b -->", {SYNC}),
    (f"a <!-- b\n\n> Name  Value\n>     --- ---\n>     a @{FACTORY}.\nc --> d", {FACTORY}),
    (f"<!----\n>@{ANOMALY}-->", {ANOMALY}),
    (f"<!-- @{FACTORY} --\t> b -->\n", {FACTORY}),
    (f"a <!-- x -- y @{INTEROP} -->", set()),
    (f"a <!-- @{OVERVIEW} ---> b @{SYNC}", {SYNC}),
    (f"a <!-- @{ANOMALY} -->-- > b", set()),
    (f"a <!-- > @{INTEROP} -->", set()),
    (f"a <!---- > @{INTEROP} -->", {INTEROP}),
]

LAZY_RULES_IN_A_LIST_ITEM = [
    (f"- \t[t](http://x/@{OVERVIEW}) a\n  - - -\n  b\n", {OVERVIEW}),
    (f"-  [t](http://x/@{SYNC}) a\n  - - -\n  b\n", {SYNC}),
    (f"- [t](http://x/@{FACTORY}) a\n- - -\nb\n", {FACTORY}),
    (f"-  [t](http://x/@{ANOMALY}) a\n - - -\n b\n", {ANOMALY}),
    (f"1.  [t](http://x/@{INTEROP}) a\n  - - -\n  b\n", {INTEROP}),
    (f"-  aa `x @{SYNC}`\n  - - -\n  b\n", {SYNC}),
    (f"- [t](http://x/@{OVERVIEW}) a\n-  -  -\nb\n", {OVERVIEW}),
    (f"> - [t](http://x/@{ANOMALY}) a\n> - - -\n> b\n", {ANOMALY}),
    (f"- a\n  [t](http://x/@{FACTORY}) b\n  - - -\n  c\n", set()),
    (f"- a\n[t](http://x/@{ANOMALY}) b\n- - -\nc\n", set()),
    (f"* [t](http://x/@{INTEROP}) a\n* * *\nb\n", set()),
    (f"- [t](http://x/@{SYNC}) a\n- - -\n", set()),
    (f"- [t](http://x/@{FACTORY}) a\n\n- - -\nb\n", set()),
    (f"- `\n* **\n`@{INTEROP}`\n", {INTEROP}),
    (f"- `a\n  ***\n  b` @{OVERVIEW}\n", {OVERVIEW}),
]

TABLE_CLOSERS = [
    (
        f"----- -------\n\\` [t](http://x/@{OVERVIEW}) <!-- x  y ```\n\nName  Value\n-- --  \nb\n",
        {OVERVIEW},
    ),
    (f"----- -------\na [t](http://x/@{SYNC}) b\n\nc\n-- --  \nd\n", {SYNC}),
    (f"----- -------\na [t](http://x/@{FACTORY}) b\n--\nd\n", {FACTORY}),
    (f"----- -------\na [t](http://x/@{ANOMALY}) b\n   -\n", {ANOMALY}),
    (f"----- -------\na [t](http://x/@{INTEROP}) b\n- -\n\nd\n", {INTEROP}),
    (f"----- -------\na [t](http://x/@{OVERVIEW}) b\n\nc\n----- -------\nd\n", {OVERVIEW}),
    (f"-- --\na [t](http://x/@{SYNC}) b\n-----\nd\n", {SYNC}),
    (f"----- -------\na [t](http://x/@{FACTORY}) b\n    -----\nd\n", set()),
    (f"- -\na[t](http://x/@{ANOMALY}) b\n-----\n", set()),
    (
        f"Name  Value\n----- -------\na b\n--\n```\nx\n-----\n\n```\nprose @{OVERVIEW}\n```\n",
        {OVERVIEW},
    ),
    (
        f"----- -------\nName  Value\n----- -------\na b\n--\n~~~\nx\n-- --\n\n~~~\n"
        f"prose @{SYNC}\n~~~\n",
        {SYNC},
    ),
    (f"----- -------\na b\n--\n\n```\nx\n-----\n\n```\nprose @{FACTORY}\n```\n", {FACTORY}),
    (f"----- -------\na b\n--\n```\nx\n-----\n\n```\n@{ANOMALY}\n```\n", set()),
    (f"Name  Value\n----- -------\na b\n-----\n`@{OVERVIEW}` b\n", set()),
    (f"```\n-\n--\n-----\n\n```\n@{OVERVIEW}", {OVERVIEW}),
    (f"~~~\n-- --\n\n@{SYNC}\n~~~\n@{SYNC}", {SYNC}),
    (f"```\n----- -------\n@{FACTORY}\n--\n```\n", set()),
]

FRAGMENTS += LIST_MARKERS_OUTSIDE_A_LIST + DEFINITION_CONTINUATIONS + UNMATCHED_BACKTICK_RUNS
FRAGMENTS += SETEXT_HEADINGS + SIMPLE_TABLES + BROKEN_COMMENT_ENDS + LAZY_RULES_IN_A_LIST_ITEM
COMMENT_BLOCKS = [
    (f"<!-- a -->\ntext @{ANOMALY}\n", {ANOMALY}),
    (f"<!-- a --> tail @{OVERVIEW}\n<!-- @{SYNC}\n-\n-->\n", {OVERVIEW}),
    (f"<!-- a\nb -->\n<!-- @{INTEROP}\n-\n-->\n", set()),
    (f" <!-- a -->\n<!-- @{FACTORY}\n-\n-->\n", set()),
    (f"text\n<!-- a -->\n<!-- @{ANOMALY}\n-\n-->\n", set()),
    (f"> <!-- a -->\n> <!-- @{INTEROP}\n> -\n> -->\n", set()),
    (f"<!-- a -->\n# h <!-- @{SYNC}\n\nx -->\n", set()),
    (f"<!-- a -- > b -->\n    @{ANOMALY}\n", {ANOMALY}),
    (f"<!-- a -->\n```\n@{INTEROP}\n```\n", set()),
    (f"<!-- x -->\n---\n    @{OVERVIEW}\n", set()),
    (f"x\n\n<!-- x -->\n===\nx [t](http://x/@{SYNC}) y\n", set()),
    (f"> <!-- x -->\n> ===\n>     @{FACTORY}\n", set()),
    (f"- x\n  <!-- x -->\n  ---\n      @{ANOMALY}\n", {ANOMALY}),
    (f"<!-- x -->\n-\n    @{INTEROP}\n", set()),
]

NOT_BLANK_TO_PANDOC = ["\u00a0", "\u3000", "\u2028", "\u0085", "\x0b", "\x0c"]
UNICODE_SPACES = [
    (text, {key})
    for char, key in zip(NOT_BLANK_TO_PANDOC, [OVERVIEW, SYNC, FACTORY, ANOMALY, INTEROP, OVERVIEW])
    for text in (f"<!-- a -->{char}\n    @{key}\n", f"a\n{char}\n    @{key}\n")
]

FRAGMENTS += TABLE_CLOSERS + COMMENT_BLOCKS + UNICODE_SPACES
ZERO_WIDTH_TABLE_CELLS = [
    (f"`\n----- -\n    {char} [](@{key})\n", {key})
    for char, key in zip("\x01\x0b\x0c\x1f\x7f", [OVERVIEW, SYNC, FACTORY, ANOMALY, INTEROP])
] + [(f">> \x0b [](@{SYNC})\n - - -\n`\n", {SYNC})]
FENCE_INFO_WORDS = [
    (f"~~~ a`b\n@{OVERVIEW}\n~~~\n", {OVERVIEW}),
    (f"``` ```@{SYNC}\n```\n", {SYNC}),
    (f"~~~ {{a b}}\n@{FACTORY}\n~~~\n", {FACTORY}),
    (f"~~~ {{.x\n@{ANOMALY}\n~~~\n", {ANOMALY}),
    (f"~~~ a {{.x}}\n@{INTEROP}\n~~~\n\n@{OVERVIEW}\n", {OVERVIEW}),
    (f'``` {{.x #y k=v k2="a b" -}}\n@{SYNC}\n```\n', set()),
]
ITEM_CONTENT_COLUMNS = [
    (f"@ex. x\n\n    @{OVERVIEW}\n", {OVERVIEW}),
    (f"(@ex) x\n\n     @{SYNC}\n", {SYNC}),
    (f"@ex.\n    @{FACTORY}\n", {FACTORY}),
    (f"@ex.\n\n    @{FACTORY}\n", {FACTORY}),
    (f"@ex.\n        @{ANOMALY}\n", set()),
    (f"-  \n      @{INTEROP}\n", {INTEROP}),
    (f"-\n     @{OVERVIEW}\n", set()),
    (f"10.  \n        @{SYNC}\n", {SYNC}),
]
DEFINITION_MARKERS = [
    (f"m\n: a)\n   : `\n1. @{FACTORY}`\n", {FACTORY}),
    (f"a)\n: `\n1. @{OVERVIEW}`\n", {OVERVIEW}),
    (f":\n\na)\n: `\n1. @{SYNC}`\n", {SYNC}),
]
MARKERS_WITH_NO_TERM = [
    (f": @{SYNC}. text\n\n@{SYNC}\n", {SYNC}),
    (f": (@{SYNC}) text\n\n@{SYNC}\n", {SYNC}),
    (f":    @{SYNC}. text\n\n@{SYNC}\n", {SYNC}),
    (f": ~~~\n@{OVERVIEW}\n~~~\n", {OVERVIEW}),
    (f"~ ~~~\n@{OVERVIEW}\n~~~\n", {OVERVIEW}),
]
TERMS_AFTER_OTHER_BLOCKS = [
    (f"<!-- c -->\nTerm\n\n:   text\n\n    @{INTEROP}\n", {INTEROP}),
    (f"::: note\nTerm\n\n:   text\n\n    @{ANOMALY}\n:::\n", {ANOMALY}),
    (f"<div>\nTerm\n\n:   text\n\n    @{FACTORY}\n</div>\n", {FACTORY}),
    (f"Term\n\n:   text\n\n    @{OVERVIEW}\n", {OVERVIEW}),
    (f"<!-- c -->\nTerm\n:   text\n\n    @{SYNC}\n", {SYNC}),
]
SHORT_TABLE_BORDERS = [
    (f"--\na `x\n@{OVERVIEW} b`\n--\n", {OVERVIEW}),
    (f"x\n\n--\na <!-- x\n@{SYNC} b -->\n--\n\nz\n", {SYNC}),
]
COMMENT_LINE_BLOCKS = [
    (f"<!---->\n <!--@{OVERVIEW}\n-\n-->\n", {OVERVIEW}),
    (f"<!---->[](@{INTEROP})\n -\n`\n", {INTEROP}),
    (f"<!--\n-\n    -->@{OVERVIEW}\n", {OVERVIEW}),
    (f"<!--\n-->x\n -\n[](@{SYNC})\n", {SYNC}),
    (f"a) <!---->[](@{FACTORY})\n    -\n]\n", {FACTORY}),
    (f"```\n<!-- x\n```\n\n<!---->[](@{SYNC})\n -\n`\n", {SYNC}),
    (f"<!-- a\n\nb -->\n\n<!---->[](@{SYNC})\n -\n`\n", {SYNC}),
    (f"<!-- a\n\nb\n<!---->[](@{SYNC})\n -\n`\n", {SYNC}),
    (
        f"<!-- @{SYNC} -->\n  `` ``` c d [t](http://x/@{SYNC})\n----- -------\n"
        f"--!> <!-- @{FACTORY} --> --!> -- > @{ANOMALY}.\n",
        {FACTORY, ANOMALY},
    ),
]
FRAGMENTS += ZERO_WIDTH_TABLE_CELLS + FENCE_INFO_WORDS + ITEM_CONTENT_COLUMNS + DEFINITION_MARKERS
FRAGMENTS += SHORT_TABLE_BORDERS + COMMENT_LINE_BLOCKS + TERMS_AFTER_OTHER_BLOCKS
FRAGMENTS += MARKERS_WITH_NO_TERM


@pytest.mark.parametrize("fragment, resolved", FRAGMENTS)
def test_each_fragment_extracts_what_pandoc_resolves(fragment, resolved):
    assert gate_ids(fragment) == resolved


@needs_pandoc
@pytest.mark.parametrize("fragment, resolved", FRAGMENTS)
def test_pandoc_still_resolves_what_each_fragment_records(fragment, resolved):
    assert pandoc_citation_ids(fragment) == resolved


@pytest.mark.parametrize(
    "fragment",
    [
        fragment
        for fragment, _ in FRAGMENTS
        if "\\begin" not in fragment and "\\end" not in fragment
    ],
)
def test_renumbering_leaves_no_citation_the_gate_extracts(fragment):
    numbers = {key: n for n, key in enumerate(references.used_citekeys(fragment), start=1)}
    assert gate_ids(references.renumber(fragment, numbers)) == set()


# Pandoc 3.1 reads these differently inside a list item's quote; 3.6 and later agree with the gate.
COMPOSED = [
    fragment
    for fragment in FRAGMENTS
    if fragment
    not in COMMENT_BLOCKS + COMMENT_LINE_BLOCKS + TERMS_AFTER_OTHER_BLOCKS + MARKERS_WITH_NO_TERM
]


def _in_list(text: str, rng: random.Random) -> str:
    marker = rng.choice(["- ", "* ", "1. ", "10. ", "a) ", "-   "])
    pad = " " * len(marker)
    lines = text.split("\n")
    return "\n".join([marker + lines[0]] + [pad + line if line else line for line in lines[1:]])


def _in_quote(text: str, _rng: random.Random) -> str:
    return "\n".join("> " + line if line else ">" for line in text.split("\n"))


def _compose(rng: random.Random) -> str:
    parts = []
    for _ in range(rng.randint(2, 5)):
        part = rng.choice(COMPOSED)[0]
        for _ in range(rng.randint(0, 2)):
            part = rng.choice([_in_list, _in_quote])(part, rng)
        parts.append(part)
    return "\n\n".join(parts) + "\n"


@needs_pandoc
@pytest.mark.parametrize("seed", range(60))
def test_random_compositions_extract_what_pandoc_resolves(seed):
    text = _compose(random.Random(944_000 + seed))
    assert_agrees_with_pandoc(gate_ids(text), text)


_BEFORE = list("-_%+*~/:#)\"'!&=?.,;|^{}(\\") + ["\\\\", "\\\\\\", "x", "é", "²", "·", "…", " "]
_KEY = list("aZ09_-:.#%&+?~/*'é日üÅⅫ²ʼ·→́ ") + ["--", "aa", "b1"]


def _at_tokens(rng: random.Random) -> str:
    tokens = []
    for _ in range(rng.randint(3, 8)):
        before = "".join(rng.choice(_BEFORE) for _ in range(rng.randint(0, 2)))
        key = "".join(rng.choice(_KEY) for _ in range(rng.randint(1, 5)))
        tokens.append(f"{before}@{key}")
    return "Text " + " ".join(tokens) + "\n"


@needs_pandoc
@pytest.mark.parametrize("seed", range(80))
def test_random_characters_around_an_at_extract_what_pandoc_resolves(seed):
    text = _at_tokens(random.Random(1021_000 + seed))
    assert_agrees_with_pandoc({key.split("--")[0] for key in gate_ids(text)}, text)


class TestDeliberateDisagreements:
    @needs_pandoc
    def test_the_comment_block_reading_takes_a_dash_under_a_multiline_comment_for_a_heading(self):
        text = f"- <!-- a -->\n  <!-- @{OVERVIEW}\n  -\n  -->\n"
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {OVERVIEW}

    @needs_pandoc
    def test_a_latex_cite_in_markdown_is_still_gated(self):
        text = "Claimed \\citep{raw_cite} and \\nocite{raw_nocite}."
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {"raw_cite", "raw_nocite"}

    @needs_pandoc
    def test_a_doubled_hyphen_keeps_the_whole_key(self):
        assert pandoc_citation_ids("[@twin--as-a-service]") == {"twin"}
        assert gate_ids("[@twin--as-a-service]") == {"twin--as-a-service"}

    TEX_COMMANDS = (
        "\\x@k_tex1 \\é@k_tex2 \\xa12@k_tex3 a\\x@k_tex4 \\\\x@k_tex5 \\1@k_tex6 \\x2b@k_tex7"
    )
    TEX_COMMAND_KEYS = {"k_tex1", "k_tex2", "k_tex3", "k_tex4"}

    def test_a_tex_command_before_an_at_opens_a_citation(self):
        assert gate_ids(self.TEX_COMMANDS) == self.TEX_COMMAND_KEYS

    @needs_pandoc
    def test_no_pandoc_cites_after_a_tex_command_what_the_gate_does_not(self):
        assert "k_tex3" in pandoc_citation_ids(self.TEX_COMMANDS)
        assert pandoc_citation_ids(self.TEX_COMMANDS) <= self.TEX_COMMAND_KEYS

    @needs_pandoc
    def test_a_tex_command_taking_an_argument_still_opens_a_citation(self):
        text = "\\b@tex_arg and \\emph@tex_arg2"
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {"tex_arg", "tex_arg2"}

    @needs_pandoc
    def test_an_abandoned_emphasis_opener_still_opens_a_citation(self):
        text = "*@star_a *@star_b"
        assert pandoc_citation_ids(text) == {"star_a"}
        assert gate_ids(text) == {"star_a", "star_b"}

    @needs_pandoc
    def test_math_is_not_blanked(self):
        text = "$@math_token$ and @after_math"
        assert pandoc_citation_ids(text) == {"after_math"}
        assert gate_ids(text) == {"math_token", "after_math"}

    @needs_pandoc
    @pytest.mark.parametrize(
        "text",
        [
            f"Name  Value\n----- -------\n    @{ANOMALY}  b\n\nx",
            f"    @{ANOMALY}  Value\n----- -------\naa    b\n\nx",
            f"Name  Value\n----- -------\naa    b\n```\n@{ANOMALY}\n```\n\nx",
        ],
    )
    def test_a_key_a_table_column_cuts_is_reported_whole_where_pandoc_cites_its_start(self, text):
        cut = pandoc_citation_ids(text)
        assert cut and all(ANOMALY.startswith(key) and key != ANOMALY for key in cut)
        assert gate_ids(text) == {ANOMALY}

    @needs_pandoc
    @pytest.mark.parametrize(
        "row",
        [
            f"日本語 `@{ANOMALY}`",
            f"日本  `@{ANOMALY}`",
            f"日本語 [t](http://x/@{ANOMALY})",
        ],
    )
    def test_a_table_row_with_a_character_not_one_column_wide_is_read_as_prose(self, row):
        text = f"Name  Value\n----- -------\n{row}\n\nx"
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {ANOMALY}

    @needs_pandoc
    def test_a_footnote_nothing_refers_to_is_still_gated(self):
        text = f"Text.\n\n[^n]: note @{OVERVIEW}\n"
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {OVERVIEW}

    def test_a_whole_brace_first_note_reports_the_fragment_biblatex_does_not_cite(self):
        text = f"\\cite[{{see]{{{SYNC}}}}}]{{{OVERVIEW}}}"
        assert {key for _, key in citation_gate.extract_citekeys(text, latex=True)} == {
            OVERVIEW,
            SYNC,
        }

    @needs_pandoc
    @pytest.mark.parametrize("ending", ["", " ", "\t"])
    def test_a_comment_ending_a_line_does_not_end_the_paragraph(self, ending):
        text = f"<!-- a -->{ending}\n    @{FACTORY}\n"
        assert pandoc_citation_ids(text) == set()
        assert gate_ids(text) == {FACTORY}

    EXAMPLE_MARKERS_PANDOC_3_1_CITES = [
        f"1. \\`\n    @{OVERVIEW}. `\n",
        f"- a \\`\n    @{OVERVIEW}. `\n",
        f"- \\``\n    @{OVERVIEW}. ``\n\nSee @{OVERVIEW} again.\n",
    ]

    @pytest.mark.parametrize("text", EXAMPLE_MARKERS_PANDOC_3_1_CITES)
    def test_an_example_marker_after_an_escaped_backtick_is_also_read_as_a_citation(self, text):
        assert gate_ids(text) == {OVERVIEW}

    @needs_pandoc
    @pytest.mark.parametrize("text", EXAMPLE_MARKERS_PANDOC_3_1_CITES)
    def test_pandoc_3_1_cites_that_example_marker_and_3_6_reads_a_list_item(self, text):
        assert pandoc_citation_ids(text) == (set() if _pandoc_version() >= RECORDED else {OVERVIEW})

    def test_an_example_marker_with_no_escaped_backtick_before_it_is_a_list_item(self):
        assert gate_ids(f"1. a `\n    @{OVERVIEW}. `\n\n@{OVERVIEW}\n") == set()


FORMERLY_MISSED = [
    f"`\n-\n`@{OVERVIEW}`\n-\n",
    f"`\n-\n`<!--@{OVERVIEW}\n-->\n",
    f"- `\n  --\n`@{OVERVIEW}`\n-\n",
    f"`\n=\n`@{OVERVIEW}`\n",
    f"1.\n1.\n-\n    @{OVERVIEW}\n",
    f"1.\n1. [](@{OVERVIEW})\n-- -\n.\n",
    f"1.\n\n1.\n-\n    @{OVERVIEW}\n",
    f"1.\n\n1. [](@{OVERVIEW})\n-- -\n.\n",
    f"i.\nii.\n-\n    @{OVERVIEW}\n",
    f"i.\nii. [](@{OVERVIEW})\n-- -\n.\n",
    f"I)\nII)\n-\n    @{OVERVIEW}\n",
    f"i.\n\nii.\n-\n    @{OVERVIEW}\n",
    f"<!--\n-->\u3000\n -\n<!--@{OVERVIEW}-->\n",
    f"><!--\n-->\x0c\n>- -\n[](@{OVERVIEW})\n",
    f"><!--\n-->x\n>- -\n[](@{OVERVIEW})\n",
    f"<!---->\n <!--@{OVERVIEW}\n-\n-->\n",
    f"><!--\n-->\x0c\n----- -\n x  y [](@{OVERVIEW})\n",
    f"<!---->--\n<!--@{OVERVIEW}\n-->\n-",
    f"<!---->\ne\n -\n<!--\n\ne\n -\n-->\n[](@{OVERVIEW})",
    f"\\` `\n-\n@{OVERVIEW}. `",
    f"<!---->\n-- -\n.\n\n<!--@{OVERVIEW}-->\n -",
    f"<!----><!---->[](@{OVERVIEW})\n -\n>",
    f"- <!----><!---->[](@{OVERVIEW})\n   -\n>",
    f"`c``\n-\n@{OVERVIEW}. `",
    f"m\n: \n@)\n\na)\n   : `\n  @{OVERVIEW})\n",
    f"<!-->\n\n><!--\n-->x\n- -\n> [](@{OVERVIEW})",
    f"<!----\n\n><!--\n-->x\n- -\n> [](@{OVERVIEW})",
    f"> <!---->[](@{OVERVIEW})\n>  -\n> x\n",
    f"> <!----><!---->[](@{OVERVIEW})\n>  -\n> x\n",
    f"- <!-- @{SYNC} --> <!-- @{FACTORY} --> c d\n -  -  -\n"
    f"  [t](http://x/@{ANOMALY}) \\` \\`\n\n<!-- @{INTEROP} -->\t\n- - -\n"
    f"  `` ``` c d [t](http://x/@{SYNC})\n\nName  Value\n"
    f"----- -------\n<!-- \\` --!>\n\n--!> <!-- @{OVERVIEW} --> --!> -- > @{FACTORY}.\n-----\n",
]


@needs_pandoc
@pytest.mark.parametrize("text", FORMERLY_MISSED)
def test_a_document_once_missed_is_now_gated(text):
    assert pandoc_citation_ids(text) <= gate_ids(text)


QUOTES_WITH_LAZY_INDENTED_LINES = [
    f"> x\n>\n    @{OVERVIEW}\n",
    f"> - a\n>\n      @{OVERVIEW}\n",
    f"> x\n> ----- -\n x  y [](@{OVERVIEW})\n",
    f"> x\n> ----- -\n\t x  y [](@{OVERVIEW})\n",
    f"> x\n> ----- -\n      x  y [](@{OVERVIEW})\n",
]


@needs_pandoc
@pytest.mark.parametrize("text", QUOTES_WITH_LAZY_INDENTED_LINES)
def test_a_quotes_lazy_line_is_read_without_its_indent_as_pandoc_reads_it(text):
    assert pandoc_citation_ids(text) == {OVERVIEW}
    assert gate_ids(text) == {OVERVIEW}


@needs_pandoc
@pytest.mark.parametrize("space", [" ", "\xa0", "\x0b", "\x0c"], ids=["space", "nbsp", "vt", "ff"])
def test_a_comment_rest_heading_a_table_in_a_quote_is_gated(space):
    text = f"><!--\n-->{space}\n----- -\n x  y [](@{OVERVIEW})\n"
    assert pandoc_citation_ids(text) <= gate_ids(text)


def _miss(text: str, name: str, reason: str, *, only_3_15: bool = False):
    marks = [pytest.mark.xfail(strict=True, reason=reason)]
    if only_3_15:
        marks.append(
            pytest.mark.skipif(_pandoc_version() < (3, 15), reason="pandoc 3.15 reads it so")
        )
    return pytest.param(text, id=name, marks=marks)


RECORDED_MISSES = [
    _miss(
        f"10. Term\n    : def\n      1. b\n\n             @{OVERVIEW}\n",
        "list-in-a-definition-in-a-list-item",
        "a definition's nested list item takes the indented line as code",
    ),
    _miss(
        f"\u2028\n=\n    <!--\n`\n-\n-->`@{OVERVIEW}`\n-",
        "code-span-on-a-heading-line-running-to-a-later-underline",
        "a code span opened on a heading's line makes the heading end at a later underline",
    ),
]


@needs_pandoc
@pytest.mark.parametrize("text", RECORDED_MISSES)
def test_a_recorded_miss_still_misses(text):
    assert pandoc_citation_ids(text) <= gate_ids(text)


LATEX_UNDER_COMMENT_LINES = [
    f"<!---->\n <!--\\citep{{{OVERVIEW}}}\n-\n-->\n",
    f"<!---->[](\\citep{{{OVERVIEW}}})\n -\n`\n",
    f"<!--\n-\n    -->\\citep{{{OVERVIEW}}}\n",
    f"<!--\n-->x\n -\n[](\\citep{{{OVERVIEW}}})\n",
]


class TestRawTexInMarkdown:
    @pytest.mark.parametrize("text", LATEX_UNDER_COMMENT_LINES)
    def test_a_latex_cite_only_the_comment_block_reading_sees_is_gated(self, text):
        assert gate_ids(text) == {OVERVIEW}

    @needs_pandoc
    @pytest.mark.parametrize("text", LATEX_UNDER_COMMENT_LINES)
    def test_pandoc_passes_that_latex_cite_to_latex(self, text):
        latex = subprocess.run(
            [PANDOC, "-f", "markdown", "-t", "latex"],
            input=text,
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
        ).stdout
        assert f"\\citep{{{OVERVIEW}}}" in latex

    def test_an_indented_cite_inside_an_environment_is_gated(self):
        text = "\\begin{figure}\n\n    \\caption{From \\citet{env_key}}\n\n\\end{figure}\n"
        assert gate_ids(text) == {"env_key"}

    def test_nested_environments_close_at_their_own_end(self):
        text = (
            "\\begin{itemize}\n\\item a\n\\begin{itemize}\n\\item b\n\\end{itemize}\n"
            "\n    \\citep{outer_key}\n\\end{itemize}\n\n    @code_after\n"
        )
        assert gate_ids(text) == {"outer_key"}

    def test_an_environment_opened_mid_paragraph_still_counts(self):
        assert gate_ids("a \\begin{x}\n\n    \\citep{mid_key}\n\n\\end{x}\n") == {"mid_key"}

    def test_a_raw_latex_fence_or_span_is_gated(self):
        text = "```{=latex}\n\\citep{fence_key}\n```\n\nand `\\citet{span_key}`{=latex}\n"
        assert gate_ids(text) == {"fence_key", "span_key"}

    def test_an_environment_inside_one_paragraph_is_gated(self):
        text = "a \\begin{x} \\citep{env_inline} \\end{x} b @after_env"
        assert gate_ids(text) == {"env_inline", "after_env"}

    def test_an_unmatched_begin_is_prose(self):
        assert gate_ids("\\begin{x}\n\n    @code_key\n") == set()


class TestBracedKeys:
    def test_each_braced_form_is_extracted_with_its_line(self):
        text = "Shown by @{fake.key}\nand [@{other}; -@{a{b}c}].\n"
        assert citation_gate.extract_citekeys(text) == [
            (1, "fake.key"),
            (2, "other"),
            (2, "a{b}c"),
        ]

    def test_a_braced_key_not_in_the_ledger_fails_the_gate(self):
        result = citation_gate.check_text(Path("d.md"), "[@{fabricated_2026}]", {"real"})
        assert not result.ok
        assert result.unknown == [(1, "fabricated_2026")]

    def test_an_unbalanced_or_spaced_brace_is_not_a_citation(self):
        assert citation_gate.extract_citekeys("@{open and @{a b} and @{x") == []

    def test_an_overlong_braced_run_fails_closed_and_fast(self):
        text = "@{" * 50_000
        keys = citation_gate.extract_citekeys(text)
        assert keys and all(len(key) <= _braced_keys.BRACED_KEY_LIMIT for _, key in keys)

    def test_a_braced_key_in_code_is_not_a_citation(self):
        assert citation_gate.extract_citekeys("`@{in_code}` and\n\n    @{indented}\n") == []


class TestPathologicalInputsStayLinear:
    @pytest.mark.parametrize(
        "text",
        [
            "```\n" * 20_000,
            "````\n```\n" * 10_000,
            "<!--\n" * 20_000,
            "`" * 20_000 + "\n" + "``x" * 10_000,
            ">" * 5_000 + " @deep\n",
            "- " * 5_000 + "@deep\n",
            "<pre>\n" * 20_000,
            "[a](" * 20_000,
            "a\n" + "- b\n  " * 10_000,
        ],
        ids=[
            "unclosed-fences",
            "short-closers",
            "unclosed-comments",
            "backtick-runs",
            "deep-quotes",
            "deep-lists",
            "unclosed-pre",
            "unclosed-links",
            "long-list",
        ],
    )
    def test_completes(self, text):
        citation_gate.extract_citekeys(text)

    @pytest.mark.timeout(20)
    @pytest.mark.parametrize(
        "text",
        [
            "".join("`" * length + " x " for length in range(1, 400)) * 2,
            ("`" * 200 + " a ") * 1_000,
            "    @deep\n---\n" * 10_000,
            "A  B\n-- --\n" + "a  `b\n" * 20_000,
            "A  B\n-- --\na  `b\n\n" * 10_000,
            "-- --\n" * 20_000,
        ],
        ids=[
            "backtick-ladder",
            "long-unmatched-runs",
            "setext-headings",
            "long-table",
            "many-tables",
            "border-run",
        ],
    )
    def test_completes_within_its_own_limit(self, text):
        citation_gate.extract_citekeys(text)

    @staticmethod
    def _seconds(text: str) -> float:
        start = time.perf_counter()
        citation_gate.extract_citekeys(text)
        return time.perf_counter() - start

    @pytest.mark.timeout(120)
    @pytest.mark.parametrize(
        "make",
        [
            lambda n: ("a) 1) " * (6 * n) + "x\n") * 200,
            lambda n: ("(1) @a. > " * (6 * n) + "<!-- x -->\n") * 200,
            lambda n: ('~~~ {k="' + "\\\\" * (6 * n) + "x\n@a\n") * 200,
            lambda n: "<!--\n" * (1_000 * n) + "-->\n",
            lambda n: "<!-- a --> b\n" + " " * (5_000 * n) + "x\n",
            lambda n: "<!-- a -->" + "\n<!-- a --> b" * (500 * n),
            lambda n: ("`" * 200 + " a ") * (50 * n) + "\n-\n",
            lambda n: "-->" * (20_000 * n) + "x\n- -\n",
            lambda n: "`\n-\n" * (2_000 * n),
            lambda n: "1. a\n---\n" * (2_000 * n),
            lambda n: "Term\n: def\n1. a\n" * (1_000 * n),
            lambda n: "<!--\n-->x\n- -\n" * (1_000 * n) + "<!--\n" * (1_000 * n),
            lambda n: "i" * (20_000 * n) + ".\n-\n",
            lambda n: "ii.\n\n" * (2_000 * n) + "-\n",
            lambda n: "<!---->--\nx\n-\n" * (1_000 * n),
            lambda n: "> a\n" + "  b\n" * (5_000 * n),
            lambda n: "> a\n>\n" * (2_000 * n) + "    b\n",
            lambda n: "\\` " * (5_000 * n) + "\n-\n",
            lambda n: "(@a) x\n" + "- " * (5_000 * n) + "\n" + " " * (5_000 * n) + "x\n",
            lambda n: "x\n" + "- " * (5_000 * n) + "\n" + "a " * (5_000 * n) + "\n",
            lambda n: "<!-- " + "-- " * (10_000 * n) + "\n- -\nx\n",
            lambda n: "> <!---->x\n" + ">" * (20_000 * n) + " -\n> x\n",
        ],
        ids=[
            "list-markers-on-one-line",
            "list-markers-before-a-comment",
            "escapes-in-a-fence-attribute",
            "openers-before-one-closer",
            "long-line-under-a-comment",
            "many-comment-lines",
            "backticks-above-an-underline",
            "comment-closers-above-a-border",
            "headings-read-as-text",
            "items-read-before-a-rule",
            "definitions-ended-at-a-marker",
            "comment-rests-split",
            "long-roman-marker-above-a-rule",
            "loose-items-before-a-rule",
            "one-line-comments-split",
            "lazy-lines-read-flush",
            "quote-lines-before-an-indented-line",
            "escaped-backticks-above-an-underline",
            "markers-after-an-example-list",
            "many-columns-under-a-header",
            "an-unclosed-comment-of-dashes",
            "quote-markers-before-a-border",
        ],
    )
    def test_grows_linearly(self, make):
        small, large = make(1), make(16)
        limit = 40 * min(self._seconds(small) for _ in range(3)) + 0.5
        assert any(self._seconds(large) < limit for _ in range(3))


SUFFIX_RULE = re.compile(r"""suffix(?:\.lower\(\))?\s*==\s*["']\.tex["']""")


def test_no_caller_derives_the_latex_flag_from_a_suffix_itself():
    reader = ROOT / "chitragupta" / "core" / "markup" / "citekeys.py"
    offenders = [
        f"{path.relative_to(ROOT)}:{n}"
        for top in ("chitragupta", "scripts", ".claude/hooks")
        for path in sorted((ROOT / top).rglob("*.py"))
        if path != reader
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if SUFFIX_RULE.search(line)
    ]
    assert offenders == []
