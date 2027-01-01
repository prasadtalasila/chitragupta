import pytest

from chitragupta.core.draft.style.spelling.mask import mask

LATEX = r"""\section{Intro}\label{sec:intrq}
See \url{http://exmpl.com/a_b} and \ref{fig:wrnog}, \eqref{eq:wrnog}.
\texttt{cod\_wrd {nested}} stays, \includegraphics[width=2in]{figs/wrnog} too.
\href{http://exmpl.com}{linked prose}
\begin{equation}\label{eq:one}
  wrnog = xyzq
\end{equation}
\begin{align*}
  abcq &= 1
\end{align*}
\[ mathq + 1 \]
$$ dispq $$
\(inlq\) and $inmq$ here.
\begin{figure}[htbp]
\begin{tabular}{lcr}
\begin{verbatim}
verbq
\end{verbatim}
    indented prose
% commentq
A line\\[2pt] kept words.
``quoted wrnog'' after.
\verb|vrbq| \citep{sample_dt_overview_2024}
"""

HIDDEN = (
    "intrq exmpl wrnog cod_wrd nested figs xyzq abcq mathq dispq inlq inmq htbp lcr verbq "
    "commentq quoted vrbq sample_dt"
).split()


def same_shape(text, masked):
    assert [len(line) for line in masked.split("\n")] == [len(line) for line in text.split("\n")]


class TestLatex:
    @pytest.mark.parametrize("word", HIDDEN)
    def test_markup_arguments_and_maths_are_blanked(self, word):
        assert word not in mask(LATEX, latex=True)

    def test_length_and_lines_are_unchanged(self):
        same_shape(LATEX, mask(LATEX, latex=True))

    @pytest.mark.parametrize("words", ["linked prose", "stays", "indented prose", "kept words"])
    def test_prose_stays_in_its_place(self, words):
        assert mask(LATEX, latex=True).index(words) == LATEX.index(words)

    def test_an_indented_line_is_not_a_code_block(self):
        assert mask("\tprose here\n", latex=True) == ".prose here\n"


MARKDOWN = """# Title

Text `codq` then $mathq$ and [a link](http://exmpl.com/urlq) <http://autq.com>.
See [@sample_dt_overview_2024, p. 3] and @sample_dt_sync_2023, or www.bareq.org today.

$$
dispq = 1
$$

> blockq quoted

He said "inlq" once, for $5 and $10 in all.

```
fencq
```

    indcq = 1

<!-- commq -->
"""


class TestMarkdown:
    @pytest.mark.parametrize(
        "word",
        "codq mathq urlq autq sample_dt bareq dispq blockq inlq fencq indcq commq".split(),
    )
    def test_what_is_not_prose_is_blanked(self, word):
        assert word not in mask(MARKDOWN, latex=False)

    def test_length_and_lines_are_unchanged(self):
        same_shape(MARKDOWN, mask(MARKDOWN, latex=False))

    @pytest.mark.parametrize("words", ["a link", "today", "once", "in all"])
    def test_prose_stays_in_its_place(self, words):
        assert mask(MARKDOWN, latex=False).index(words) == MARKDOWN.index(words)


CITING = r"""As \parencite{sample_dt_overview_2024} shows, \textcite[p.~3]{sample_dt_sync_2023} and
\autocites{sample_dt_factory_2022}{sample_std_interop_2021} agree.
\begin{thebibliography}{9}
\bibitem{sample_ml_anomaly_2023} A. Authorq, Titleq, 2023.
\end{thebibliography}
kept words
"""


@pytest.mark.parametrize("word", ["sample_", "Authorq", "Titleq"])
def test_every_citation_command_and_the_bibliography_are_blanked(word):
    assert word not in mask(CITING, latex=True)


def test_the_prose_around_citations_stays_in_its_place():
    masked = mask(CITING, latex=True)
    same_shape(CITING, masked)
    for words in ("shows", "agree", "kept words"):
        assert masked.index(words) == CITING.index(words)
