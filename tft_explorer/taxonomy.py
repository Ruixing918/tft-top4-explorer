"""Conservative public Set 19 allowlists for the player-facing explorer.

Unclassified IDs are excluded, never inferred to be ordinary equipment. See
data/catalog/classification.json for sources and all excluded categories.
"""

import json
from pathlib import Path


class GameTaxonomy:
    """Disjoint exact-ID groups; utility items and solo traits cannot leak in."""

    def __init__(self, payload):
        self.ordinary = frozenset(payload['ordinary_items'])
        self.artifacts = frozenset(payload['artifact_items'])
        self.traits = frozenset(payload['regular_traits'])
        if self.ordinary & self.artifacts:
            raise ValueError('Equipment groups must be disjoint.')

    @classmethod
    def from_file(cls, path: Path):
        return cls(json.loads(Path(path).read_text(encoding='utf-8')))

    def items(self, group):
        if group == 'ordinary':
            return self.ordinary
        if group == 'artifact':
            return self.artifacts
        raise ValueError('Unknown equipment group.')

    def item_group(self, identifier):
        if identifier in self.ordinary:
            return 'ordinary'
        if identifier in self.artifacts:
            return 'artifact'
        return None
