"""resourcelib-views — ranked dossier pages from a resourcelib YAML.

A plugin for [resourcelib](https://github.com/Light-Kit/resourcelib).
Consumes the same `Doc` / `Item` data model; adds two outputs:

* `resourcelib-views rank` — print the top-N people / institutes / themes.
* `resourcelib-views generate` — write one templated Markdown dossier
  per top entity to a directory tree.

The ranking is intentionally simple: substring-frequency over the
existing YAML, not a semantic similarity computation.
"""

from .rank import Ranking, rank_institutes, rank_people, rank_themes
from .generate import generate_dossiers

__version__ = "0.1.0"
__all__ = [
    "Ranking",
    "rank_people",
    "rank_institutes",
    "rank_themes",
    "generate_dossiers",
]
