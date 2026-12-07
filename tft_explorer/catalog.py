"""Presentation-only names from a pinned public catalog; IDs drive all analysis."""

import json
import re
from collections import Counter
from pathlib import Path

from .analysis import FeatureKey


def cleaned_trait_name(key: FeatureKey) -> str | None:
    """Strip the Set 19 unique-trait wrapper for display, preserving source IDs."""
    if key.kind != "trait":
        return None
    match = re.fullmatch(r"DA_(.+)19_UniqueTrait", key.identifier)
    return match.group(1) if match else None


class FeatureCatalog:
    """Map exact namespaced IDs to localized labels, without merging observations.

    Set 19 unique-trait IDs display their cleaned core. Other unknown IDs remain
    visible verbatim. Duplicate localized names are qualified
    with their source IDs so widgets never confuse two different features.
    """

    def __init__(self, payload: dict | None = None):
        payload = payload or {}
        self.provider = payload.get("provider", "")
        self.release = payload.get("release", "")
        self.entries = {}
        self.champions = payload.get('champions', {})
        for plural, kind in (("traits", "trait"), ("items", "item")):
            for identifier, names in payload.get(plural, {}).items():
                if not isinstance(names, dict):
                    raise ValueError("Invalid feature-name catalog entry.")
                self.entries[FeatureKey(kind, identifier)] = {
                    language: name for language, name in names.items()
                    if language in ("en", "zh") and isinstance(name, str) and name.strip()
                }
        self._duplicates = {
            (kind, language): Counter(
                self.name(key, language) for key in self.entries if key.kind == kind
            ) for kind in ("trait", "item") for language in ("en", "zh")
        }

    @classmethod
    def from_file(cls, path: Path):
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise ValueError("Unsupported name-catalog schema.")
        return cls(payload)

    def name(self, key: FeatureKey, language: str = "zh") -> str:
        cleaned = cleaned_trait_name(key)
        if cleaned is not None:
            return cleaned
        names = self.entries.get(key, {})
        return names.get(language) or names.get("en") or key.identifier

    def label(self, key: FeatureKey, language: str = "zh") -> str:
        name = self.name(key, language)
        if name != key.identifier and self._duplicates.get((key.kind, language), {}).get(name, 0) > 1:
            return f"{name} · {key.identifier}"
        return name

    def matches(self, key: FeatureKey, text: str) -> bool:
        needle = text.strip().casefold()
        values = (key.identifier, self.name(key), *self.entries.get(key, {}).values())
        return any(needle in value.casefold() for value in values)

    def champion_name(self, identifier, language='zh'):
        names = self.champions.get(identifier, {})
        name = names.get(language) or names.get('en') or identifier
        if identifier == 'DA_Akali_TrueDamage19':
            return name + ('（真实伤害）' if language == 'zh' else ' (True Damage)')
        if identifier == 'DA_AkaliKDA19':
            return name + ('（K/DA）' if language == 'zh' else ' (K/DA)')
        return name


def is_unique_trait(key: FeatureKey) -> bool:
    """Solo-artist IDs, including Seraphine's three named progression states."""
    return key.kind == "trait" and (key.identifier.casefold().endswith("_uniquetrait")
        or key.identifier in {'DA_Seraphine19_IndieTrait', 'DA_Seraphine19_RisingStarTrait', 'DA_Seraphine19_SuperstarTrait'})
