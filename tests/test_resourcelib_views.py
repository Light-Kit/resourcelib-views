"""Tests for resourcelib-views."""

from __future__ import annotations

import pathlib
import subprocess
import sys
import textwrap

import pytest

from resourcelib import load

from resourcelib_views import generate_dossiers, rank_institutes, rank_people, rank_themes
from resourcelib_views.generate import render_institute_dossier, render_person_dossier, render_theme_dossier


def _write(path: pathlib.Path, content: str) -> pathlib.Path:
    path.write_text(textwrap.dedent(content))
    return path


def _fixture() -> str:
    return """\
    title: Mini corpus
    subtitle: A tiny example for testing views
    vocab:
      kind:
        paper: A paper
        tool: A tool
        person: A person
        org: An org
      topics: [alpha, beta, gamma]
      status:
        published: Out
        launched: Released
      org_type:
        academic: A lab
      region:
        US: United States
        CN: China
    items:
      - id: alice-person
        kind: person
        name: Alice Example
        venue: Example University
        topics: [alpha, beta]
        status: launched
        org_type: academic
        region: US
        why: Alice runs the show.

      - id: bob-person
        kind: person
        name: Bob Cite
        venue: Cite Lab
        topics: [gamma]
        status: launched
        org_type: academic
        region: CN
        why: Bob writes a few papers.

      - id: example-uni
        kind: org
        name: Example University
        venue: Example University
        topics: [alpha]
        status: launched
        org_type: academic
        region: US
        why: Hub of activity.

      - id: paper-1
        kind: paper
        name: First paper
        authors: Alice Example et al.
        venue: Example University
        year: 2026
        topics: [alpha, beta]
        status: published
        org_type: academic
        region: US
        why: A reason.

      - id: paper-2
        kind: paper
        name: Second paper
        authors: Alice Example, Bob Cite
        venue: Cite Lab
        year: 2026
        topics: [alpha]
        status: published
        org_type: academic
        region: US
        why: Another reason.

      - id: tool-1
        kind: tool
        name: AlphaTool
        venue: Example University
        topics: [alpha]
        status: launched
        org_type: academic
        region: US
        why: Alice's tool.
    """


def test_rank_people(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranked = rank_people(doc, top_n=10)

    # Alice should outrank Bob: she's named in paper-1, paper-2, tool-1, example-uni.
    assert ranked[0].target.id == "alice-person"
    assert ranked[0].score >= 3
    assert ranked[1].target.id == "bob-person"
    assert ranked[1].score >= 1
    # Score is strictly higher for Alice.
    assert ranked[0].score > ranked[1].score


def test_rank_institutes(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranked = rank_institutes(doc, top_n=10)

    # Example University appears in alice's venue, paper-1's venue, the tool's venue
    # (paper-2 is at Cite Lab — doesn't mention Example University).
    assert ranked[0].target.id == "example-uni"
    assert ranked[0].score >= 3


def test_rank_themes(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranked = rank_themes(doc, top_n=10)

    # alpha is the most common topic.
    assert ranked[0].target == "alpha"
    assert ranked[0].score >= 5


def test_dossier_renders_person(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranking = rank_people(doc, top_n=1)[0]
    md = render_person_dossier(ranking, doc)
    assert "# Alice Example" in md
    assert "Mentions in corpus" in md
    assert "Work in our corpus" in md
    assert "First paper" in md


def test_dossier_renders_institute(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranking = rank_institutes(doc, top_n=1)[0]
    md = render_institute_dossier(ranking, doc)
    assert "# Example University" in md
    assert "Papers" in md
    assert "Tools shipped" in md or "AlphaTool" in md


def test_dossier_renders_theme(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    ranking = rank_themes(doc, top_n=1)[0]
    md = render_theme_dossier(ranking, doc)
    assert "Theme — alpha" in md
    assert "Papers" in md


def test_generate_dossiers_layout(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    doc = load(p)
    out = tmp_path / "views"
    written = generate_dossiers(doc, out, top_people=2, top_institutes=2, top_themes=2)

    assert (out / "people" / "alice-person.md").exists()
    assert (out / "institutes" / "example-uni.md").exists()
    assert (out / "themes" / "alpha.md").exists()
    assert (out / "index.md").exists()
    assert len(written) == 2 + 1 + 2 + 1  # 2 people + 1 institute (only one in fixture) + 2 themes + 1 index


def test_cli_rank(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    r = subprocess.run(
        [sys.executable, "-m", "resourcelib_views.cli", "rank", str(p), "--by", "people"],
        capture_output=True, text=True,
        cwd=pathlib.Path(__file__).resolve().parents[1],
    )
    assert r.returncode == 0, r.stderr
    assert "Alice Example" in r.stdout


def test_cli_generate(tmp_path):
    p = _write(tmp_path / "doc.yaml", _fixture())
    out = tmp_path / "views"
    r = subprocess.run(
        [
            sys.executable, "-m", "resourcelib_views.cli", "generate", str(p),
            "--out", str(out), "--top-people", "2", "--top-institutes", "2", "--top-themes", "2",
        ],
        capture_output=True, text=True,
        cwd=pathlib.Path(__file__).resolve().parents[1],
    )
    assert r.returncode == 0, r.stderr
    assert (out / "index.md").exists()
