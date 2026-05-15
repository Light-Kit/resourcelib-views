"""Ranking logic for people / institutes / themes.

People and institutes are ranked by substring-frequency: how often does
the entity's name (case-insensitive) appear in the searchable text of
other items in the corpus? Themes (= topics) are ranked by the existing
`topic_counts` helper from resourcelib core.

The mention search deliberately misses some real matches (e.g. surname
collisions, abbreviated names) — the trade is a zero-dep heuristic that
plugin users can audit at a glance. Plugins downstream can swap in a
fuzzy matcher or an LLM-based linker if they need precision.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from resourcelib import Doc, Item, items_by_kind, items_by_topic, topic_counts

# Generic words that appear in dozens of org / lab names. Matching them as
# single tokens produces massive false positives ("Virtual" hits every
# virtual-cell paper). The entity's full-name search still catches genuine
# mentions of these as part of the name.
_STOPWORDS = frozenset(
    {
        "lab",
        "labs",
        "the",
        "and",
        "for",
        "with",
        "open",
        "center",
        "centre",
        "group",
        "team",
        "institute",
        "institutes",
        "university",
        "virtual",
        "biology",
        "biotech",
        "biotechnology",
        "science",
        "sciences",
        "health",
        "medical",
        "medicine",
        "school",
        "department",
        "research",
        "artificial",
        "intelligence",
        "computational",
        "biological",
        "company",
        "consortium",
        "initiative",
        "foundation",
        "national",
        "international",
    }
)
_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]+")
_MIN_TOKEN_LEN = 4


@dataclass
class Ranking:
    """A single rank entry — the target plus its mention count and related items."""

    target: Item | str  # Item for people/institutes; str for themes
    score: int
    related: list[Item] = field(default_factory=list)

    @property
    def slug(self) -> str:
        """Filesystem-safe identifier for this ranking entry."""
        if isinstance(self.target, Item):
            return self.target.id
        return str(self.target).replace("/", "-")

    @property
    def display(self) -> str:
        """Human-readable label for this ranking entry."""
        if isinstance(self.target, Item):
            return self.target.name
        return str(self.target)


def _search_terms(item: Item) -> list[str]:
    """Tokens to search for when looking up mentions of this item.

    Strategy:
      * Generate the full name(s) as one term — "Le Song / Eric Xing"
        contributes both "Le Song" and "Eric Xing".
      * Tokenize each half on word boundaries (regex), drop stopwords
        and tokens shorter than `_MIN_TOKEN_LEN`. This kills false
        positives from generic words like "Virtual", "Lab", "Center".
      * Dedupe case-insensitively, preserve order.
    """
    raw = item.name
    halves = [p.strip() for p in raw.replace("&", "/").split("/")]

    terms: list[str] = []
    for half in halves:
        if len(half) >= _MIN_TOKEN_LEN:
            terms.append(half)
        for token in _TOKEN_RE.findall(half):
            if len(token) < _MIN_TOKEN_LEN:
                continue
            if token.lower() in _STOPWORDS:
                continue
            terms.append(token)

    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        low = t.lower()
        if low not in seen:
            seen.add(low)
            out.append(t)
    return out


def _searchable_text(item: Item) -> str:
    """Concatenated lowercased fields where mentions of other items might appear."""
    parts = [
        item.name,
        item.authors or "",
        item.venue or "",
        item.why or "",
    ]
    return " | ".join(parts).lower()


def _count_mentions(target: Item, others: Iterable[Item]) -> tuple[int, list[Item]]:
    """How many `others` mention any of `target`'s search terms."""
    terms = [t.lower() for t in _search_terms(target)]
    if not terms:
        return 0, []
    related: list[Item] = []
    for o in others:
        text = _searchable_text(o)
        if any(term in text for term in terms):
            related.append(o)
    return len(related), related


def rank_people(doc: Doc, top_n: int = 10) -> list[Ranking]:
    """Top-N `kind: person` items by mentions across the rest of the corpus."""
    by_kind = items_by_kind(doc)
    people = by_kind.get("person", [])
    other_items = [i for i in doc.items if i.kind != "person"]

    rankings = []
    for person in people:
        score, related = _count_mentions(person, other_items)
        rankings.append(Ranking(target=person, score=score, related=related))

    rankings.sort(key=lambda r: (-r.score, r.target.id))  # type: ignore[union-attr]
    return rankings[:top_n]


def rank_institutes(doc: Doc, top_n: int = 10) -> list[Ranking]:
    """Top-N `kind: org` items by mentions across the rest of the corpus."""
    by_kind = items_by_kind(doc)
    orgs = by_kind.get("org", [])
    other_items = [i for i in doc.items if i.kind != "org"]

    rankings = []
    for org in orgs:
        score, related = _count_mentions(org, other_items)
        rankings.append(Ranking(target=org, score=score, related=related))

    rankings.sort(key=lambda r: (-r.score, r.target.id))  # type: ignore[union-attr]
    return rankings[:top_n]


def rank_themes(doc: Doc, top_n: int = 10) -> list[Ranking]:
    """Top-N topics by item frequency."""
    counts = topic_counts(doc)
    by_topic = items_by_topic(doc)

    rankings = [
        Ranking(target=topic, score=count, related=by_topic.get(topic, []))
        for topic, count in counts.most_common(top_n)
    ]
    return rankings
