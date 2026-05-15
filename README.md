# resourcelib-views

Ranked dossier pages — top people, institutes, and themes — generated
from a [resourcelib](https://github.com/Light-Kit/resourcelib) YAML.

`resourcelib-views` is a **plugin** for resourcelib. The core stays
small (schema + validator + base renderer); views like this one layer
on top via `pip install`. You write a YAML once; multiple plugins
consume it.

## What it does

Two CLI commands:

```bash
# Print a ranked list to stdout.
resourcelib-views rank corpus.yaml --by people --top 10

# Generate one Markdown dossier per top entity.
resourcelib-views generate corpus.yaml --out docs/views/ \
    --top-people 10 --top-institutes 10 --top-themes 10
```

The output of `generate` is a directory tree:

```
docs/views/
├── index.md           # overall ranked-list landing page
├── people/
│   ├── alice-person.md
│   └── bob-person.md
├── institutes/
│   ├── example-uni.md
│   └── ...
└── themes/
    ├── alpha.md
    └── ...
```

Each dossier follows a fixed template per kind — Person dossiers lead
with affiliations + mentions count + the YAML's `why` line, then list
every corpus item that mentions the person. Institute dossiers slice
related items by kind (papers / tools / people / money moves). Theme
dossiers slice the topic's items by kind.

## How ranking works

People and institutes are ranked by **substring frequency**: how often
does the entity's name (case-insensitive) appear in the searchable text
of other items? The search runs over each other item's `name`,
`authors`, `venue`, and `why` fields.

Themes use the existing `topic_counts` helper from resourcelib core.

The substring approach is deliberately simple — it misses some real
matches (e.g. surname collisions, abbreviated names, transliterations).
That trade keeps the plugin auditable and zero-dep. Downstream plugins
can swap in a fuzzy matcher or LLM-based entity linker if they need
better recall.

## Output template per kind

### Person dossier

```
# {name}
**Mentions in corpus:** {N}
**Affiliation:** {venue}
**Region:** {region}
**Profile:** <{url}>

## TL;DR
{why}

### Work in our corpus
- **{item.name}** — {authors}, {venue}, {year}
  _{item.why}_
- ...

---
_Regenerated {YYYY-MM-DD} from a {N}-item corpus by resourcelib-views._
```

### Institute dossier

Same shape, but the "Work in our corpus" section is sliced into
sub-headings by kind (Papers / Tools shipped / People / Money moves /
Datasets / Benchmarks / Events).

### Theme dossier

```
# Theme — {topic}
**Items in corpus:** {N}

### Papers
### Reviews
### Tools
### Benchmarks
...
```

## Installation

```bash
pip install resourcelib-views
```

For development:

```bash
pip install -e ".[test]"
pytest -q
```

The plugin pins `resourcelib>=0.2` because it uses the
`items_by_topic` / `kind_counts` / `topic_counts` aggregation helpers
introduced in core 0.2.

## How this plugin is structured (for plugin authors)

```
resourcelib_views/
├── __init__.py    # re-exports Ranking + the three rank_* functions
├── rank.py        # substring-mention ranker
├── generate.py    # markdown templates + per-entity rendering
└── cli.py         # argparse CLI (`resourcelib-views` entry point)
```

The contract with the core is tiny. It imports:

```python
from resourcelib import (
    Doc, Item, load, validate,
    items_by_kind, items_by_topic, topic_counts,
)
from resourcelib.validator import ValidationError
```

…and nothing else. That's the model for any future plugin: depend on
`resourcelib`, import the `Doc` / `Item` shape and the helpers in
`resourcelib.aggregate`, ship your own CLI.

## Licence

MIT.
