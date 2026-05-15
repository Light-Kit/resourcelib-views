"""Dossier-page generation.

For each top-ranked entity we emit one Markdown file with a fixed
template per kind (person / org / theme). Templates are pure f-strings
to keep the dependency footprint at zero.

Pages are deterministic — re-running with the same YAML produces
byte-identical output. A small footer records the regeneration time and
item count so readers know how stale the dossier is.
"""

from __future__ import annotations

import datetime
import pathlib
from typing import Iterable

from resourcelib import Doc, Item

from .rank import Ranking, rank_institutes, rank_people, rank_themes


def _item_bullet(item: Item) -> str:
    """One Markdown bullet describing an item — title, venue, year, why."""
    name = item.name
    if item.url:
        name = f"[{name}]({item.url})"

    bits = [f"**{name}**"]
    meta_parts = []
    if item.authors:
        meta_parts.append(item.authors)
    if item.venue:
        meta_parts.append(item.venue)
    if item.year:
        meta_parts.append(str(item.year))
    if meta_parts:
        bits.append(f"— {', '.join(meta_parts)}")
    if item.why:
        bits.append(f"  \n  _{item.why}_")
    return "- " + " ".join(bits)


def _related_section(related: Iterable[Item], heading: str = "Related items") -> str:
    items = list(related)
    if not items:
        return ""
    bullets = "\n".join(_item_bullet(i) for i in items)
    return f"\n### {heading}\n\n{bullets}\n"


def _footer(doc: Doc) -> str:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d")
    return (
        f"\n---\n\n"
        f"_Regenerated {stamp} from a {len(doc.items)}-item corpus by "
        f"[resourcelib-views](https://github.com/Light-Kit/resourcelib-views)._\n"
    )


def render_person_dossier(ranking: Ranking, doc: Doc) -> str:
    target = ranking.target
    assert isinstance(target, Item)

    affiliations = target.venue or "_Affiliation not recorded._"
    why = target.why or "_No bio in the corpus yet._"

    head = (
        f"# {target.name}\n\n"
        f"**Mentions in corpus:** {ranking.score}  \n"
        f"**Affiliation:** {affiliations}  \n"
        f"**Region:** {target.region or 'n/a'}  \n"
    )
    if target.url:
        head += f"**Profile:** <{target.url}>  \n"

    tldr = f"\n## TL;DR\n\n{why}\n"
    work = _related_section(ranking.related, "Work in our corpus")
    return head + tldr + work + _footer(doc)


def render_institute_dossier(ranking: Ranking, doc: Doc) -> str:
    target = ranking.target
    assert isinstance(target, Item)

    why = target.why or "_No description in the corpus yet._"

    head = (
        f"# {target.name}\n\n"
        f"**Mentions in corpus:** {ranking.score}  \n"
        f"**Type:** {target.org_type or 'n/a'}  \n"
        f"**Region:** {target.region or 'n/a'}  \n"
    )
    if target.url:
        head += f"**Site:** <{target.url}>  \n"

    tldr = f"\n## TL;DR\n\n{why}\n"

    # Slice related items by kind for readability.
    by_kind: dict[str, list[Item]] = {}
    for item in ranking.related:
        by_kind.setdefault(item.kind, []).append(item)

    sections = ""
    section_order = ["paper", "tool", "person", "move", "dataset", "benchmark", "event"]
    headings = {
        "paper": "Papers",
        "tool": "Tools shipped",
        "person": "People",
        "move": "Money moves",
        "dataset": "Datasets",
        "benchmark": "Benchmarks",
        "event": "Events",
    }
    for kind in section_order:
        items = by_kind.pop(kind, [])
        if items:
            sections += _related_section(items, headings[kind])
    # Anything left over (commentary, review, talk, competition...)
    for kind, items in by_kind.items():
        sections += _related_section(items, kind.title())

    return head + tldr + sections + _footer(doc)


def render_theme_dossier(ranking: Ranking, doc: Doc) -> str:
    topic = ranking.target
    assert isinstance(topic, str)

    head = (
        f"# Theme — {topic}\n\n"
        f"**Items in corpus:** {ranking.score}\n"
    )

    by_kind: dict[str, list[Item]] = {}
    for item in ranking.related:
        by_kind.setdefault(item.kind, []).append(item)

    sections = ""
    section_order = ["paper", "review", "tool", "benchmark", "dataset", "org", "person"]
    headings = {
        "paper": "Papers",
        "review": "Reviews",
        "tool": "Tools",
        "benchmark": "Benchmarks",
        "dataset": "Datasets",
        "org": "Organisations",
        "person": "People",
    }
    for kind in section_order:
        items = by_kind.pop(kind, [])
        if items:
            sections += _related_section(items, headings[kind])
    for kind, items in by_kind.items():
        sections += _related_section(items, kind.title())

    return head + sections + _footer(doc)


def generate_dossiers(
    doc: Doc,
    out_dir: pathlib.Path,
    *,
    top_people: int = 10,
    top_institutes: int = 10,
    top_themes: int = 10,
) -> list[pathlib.Path]:
    """Generate ranked dossier Markdown pages under `out_dir`.

    Layout:
        <out_dir>/
            people/<slug>.md
            institutes/<slug>.md
            themes/<slug>.md
            index.md
    """
    out_dir = pathlib.Path(out_dir)
    written: list[pathlib.Path] = []

    people = rank_people(doc, top_n=top_people)
    institutes = rank_institutes(doc, top_n=top_institutes)
    themes = rank_themes(doc, top_n=top_themes)

    for ranking in people:
        path = out_dir / "people" / f"{ranking.slug}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_person_dossier(ranking, doc))
        written.append(path)

    for ranking in institutes:
        path = out_dir / "institutes" / f"{ranking.slug}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_institute_dossier(ranking, doc))
        written.append(path)

    for ranking in themes:
        path = out_dir / "themes" / f"{ranking.slug}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_theme_dossier(ranking, doc))
        written.append(path)

    index_path = out_dir / "index.md"
    index_path.write_text(_render_index(people, institutes, themes, doc))
    written.append(index_path)

    return written


def _render_index(
    people: list[Ranking],
    institutes: list[Ranking],
    themes: list[Ranking],
    doc: Doc,
) -> str:
    def _list(rankings: list[Ranking], subdir: str) -> str:
        lines = []
        for r in rankings:
            lines.append(f"- [{r.display}]({subdir}/{r.slug}.md) — {r.score} mentions")
        return "\n".join(lines)

    return (
        f"# Views — {doc.title}\n\n"
        f"Ranked dossier pages generated from a {len(doc.items)}-item corpus.\n\n"
        f"## Top people\n\n{_list(people, 'people')}\n\n"
        f"## Top institutes\n\n{_list(institutes, 'institutes')}\n\n"
        f"## Top themes\n\n{_list(themes, 'themes')}\n"
        + _footer(doc)
    )
