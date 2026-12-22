"""Write network.gexf with chitragupta-importer's own writer. Rerun, from this directory:

uv run --no-project --with chitragupta-importer==0.4.0 python make_network.py
"""

import re
from datetime import date
from pathlib import Path

from chitragupta_importer.network.corpus import read_corpus
from chitragupta_importer.network.gexf import build_graph, description_for, gexf_text
from chitragupta_importer.network.matching import MatchResult, Unmatched
from chitragupta_importer.network.select import Bounds, Selection
from chitragupta_importer.network.works import Work

HERE = Path(__file__).resolve().parent
BIB = HERE.parents[2] / "docs/examples/sample-project/papers/bibliography.bib"
TODAY = date(2026, 12, 22)

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
INTEROP = "sample_std_interop_2021"
ANOMALY = "sample_ml_anomaly_2023"
HOLM, IVERSEN, JUUL, KROGH, LUND, FARAH = (f"W100000000{n}" for n in range(1, 7))


def work(wid, year, cited, recent, fwci, subfield, **known):
    fields = {"doi": "", "title": "", "venue": "", "authors": (), "oa_url": ""}
    fields |= {"work_type": "article", "retracted": False, "referenced_works": ()}
    return Work(
        id=wid,
        year=year,
        cited_by_count=cited,
        counts_by_year=((TODAY.year, recent),),
        fwci=fwci,
        subfield=subfield,
        **(fields | known),
    )


def outside(wid, title, venue, authors, *numbers, **known):
    return work(
        wid,
        *numbers,
        title=title,
        venue=venue,
        authors=authors,
        doi=f"10.5555/made-up.{wid[-1]}",
        oa_url=f"https://example.org/{wid}.pdf",
        **known,
    )


CORPUS_WORKS = {
    OVERVIEW: work("W2000000001", 2024, 46, 41, 3.1, "Control Engineering", work_type="review"),
    SYNC: work("W2000000002", 2023, 28, 24, None, "Control Engineering"),
    FACTORY: work("W2000000003", 2022, 19, 9, 1.2, "Manufacturing"),
    INTEROP: work("W2000000004", 2021, 63, 22, 2.4, "Information Systems"),
}

JOURNAL = "Made-up Journal"
OUTSIDE_WORKS = (
    outside(
        HOLM,
        "Shadow Models for Machines (made-up paper)",
        JOURNAL,
        ("Petra Holm", "Quinn Quist"),
        *(2017, 1840, 610, 14.2, "Control Engineering"),
    ),
    outside(
        IVERSEN,
        "Asset Descriptions at Scale (made-up paper)",
        JOURNAL,
        ("Rune Iversen",),
        *(2019, 322, 95, 4.0, "Information Systems"),
    ),
    outside(
        JUUL,
        "Self-Healing Twins (made-up paper)",
        "Made-up Letters",
        ("Siri Juul", "Tage Toft"),
        *(2018, 87, 6, 1.1, "Manufacturing"),
        retracted=True,
    ),
    outside(
        KROGH,
        "A Survey of Twin Maintenance (made-up paper)",
        "Made-up Surveys",
        ("Ulla Krogh", "Vera Vang", "Willy Winther"),
        *(2026, 12, 12, 5.6, "Control Engineering"),
        work_type="review",
    ),
    outside(
        LUND,
        "Twins in Small Factories (made-up paper)",
        JOURNAL,
        ("Xenia Lund",),
        *(2025, 4, 4, 0.9, "Manufacturing"),
    ),
    outside(
        FARAH,
        "Lightweight Anomaly Detection over Digital-Twin State Streams",
        "Synthetic Sample Papers",
        ("F. Farah", "G. Gupta"),
        *(2023, 15, 15, 1.6, "Artificial Intelligence"),
    ),
)

CITES = {
    OVERVIEW: (SYNC, FACTORY, INTEROP, HOLM, IVERSEN, JUUL),
    SYNC: (INTEROP, HOLM, IVERSEN, JUUL),
    FACTORY: (INTEROP, HOLM, JUUL),
    INTEROP: (HOLM, IVERSEN),
    KROGH: (OVERVIEW, SYNC, FACTORY, INTEROP),
    LUND: (OVERVIEW, FACTORY, INTEROP),
    FARAH: (OVERVIEW, SYNC, FACTORY),
}


def pinned(text):
    stamp = f'lastmodifieddate="{TODAY.isoformat()}"'
    return re.sub(r'lastmodifieddate="[^"]*"', stamp, text, count=1)


def main():
    corpus = read_corpus(BIB.read_text(encoding="utf-8"))
    matches = MatchResult(works=CORPUS_WORKS, unmatched={ANOMALY: Unmatched("no-match", ("doi",))})
    selection = Selection(
        external={paper.id: paper for paper in OUTSIDE_WORKS},
        edges=sorted((citing, cited) for citing, all_cited in CITES.items() for cited in all_cited),
        maybe_corpus={FARAH: ANOMALY},
        seen=(3, 3),
    )
    text = gexf_text(
        build_graph(corpus, matches, selection, TODAY), description_for(corpus, Bounds())
    )
    (HERE / "network.gexf").write_text(pinned(text), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
