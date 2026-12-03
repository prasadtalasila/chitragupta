import pytest

from chitragupta.core.draft.draft_title import draft_title


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


class TestMarkdown:
    def test_the_first_level_one_heading(self, tmp_path):
        text = "intro\n## Not this\n#  A survey of twins  \n# Second\n"
        path = write(tmp_path, "survey.md", text)
        assert draft_title(path) == "A survey of twins"

    def test_front_matter_is_skipped(self, tmp_path):
        path = write(tmp_path, "survey.md", "---\ntitle: x\n# not a heading\n---\n# The title\n")
        assert draft_title(path) == "The title"

    def test_unclosed_front_matter_is_all_front_matter(self, tmp_path):
        path = write(tmp_path, "survey.md", "---\n# inside\n")
        assert draft_title(path) == "survey"

    def test_a_heading_inside_a_fence_is_not_the_title(self, tmp_path):
        text = "```bash\n# a comment\n```\n~~~\n# also code\n~~~\n# Outside\n"
        assert draft_title(write(tmp_path, "t.md", text)) == "Outside"

    def test_a_closing_ats_sequence_is_dropped(self, tmp_path):
        assert draft_title(write(tmp_path, "t.md", "# Closed ##\n")) == "Closed"

    @pytest.mark.parametrize("text", ["#\n", "#hashtag\n", "    # indented code\n", "# \n"])
    def test_what_is_no_heading_falls_back_to_the_stem(self, tmp_path, text):
        assert draft_title(write(tmp_path, "notes-on-fmi.md", text)) == "notes-on-fmi"

    def test_only_the_head_of_the_file_is_read(self, tmp_path):
        path = write(tmp_path, "long.md", "line\n" * 500 + "# Too late\n")
        assert draft_title(path) == "long"


class TestLatex:
    @pytest.mark.parametrize(
        ("text", "title"),
        [
            ("\\chapter{Background}\n", "Background"),
            ("% \\section{commented}\n\\section*{ Starred }\n", "Starred"),
            ("\\section[Short]{The {nested} \\emph{title}}\n", "The {nested} \\emph{title}"),
            ("\\label{x}\n\\chapter\n{Split}\n", "Split"),
        ],
    )
    def test_the_first_chapter_or_section(self, tmp_path, text, title):
        assert draft_title(write(tmp_path, "ch.tex", text)) == title

    @pytest.mark.parametrize("text", ["no heading\n", "\\section{unclosed\n", "\\section{ }\n"])
    def test_no_usable_heading_falls_back_to_the_stem(self, tmp_path, text):
        assert draft_title(write(tmp_path, "background.tex", text)) == "background"
