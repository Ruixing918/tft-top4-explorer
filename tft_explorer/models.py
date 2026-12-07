"""Validated domain objects extracted from final-board match snapshots."""

from dataclasses import dataclass


class DataQualityError(ValueError):
    """A match cannot support the project's standard-ranked statistics."""


@dataclass(frozen=True)
class ParticipantRecord:
    """One player's final board in one match, without account identifiers.

    Invariants: placement is an integer in 1..8; traits are activated traits only;
    traits and items are immutable sets, so duplicates on a board count once.
    """

    match_id: str
    placement: int
    active_traits: frozenset[str]
    items: frozenset[str]

    def __post_init__(self):
        if not isinstance(self.match_id, str) or not self.match_id.strip():
            raise DataQualityError("Match ID must be a nonempty string.")
        if type(self.placement) is not int or not 1 <= self.placement <= 8:
            raise DataQualityError("Placement must be an integer from 1 through 8.")
        for features in (self.active_traits, self.items):
            if not isinstance(features, frozenset) or any(
                not isinstance(value, str) or not value.strip() for value in features
            ):
                raise DataQualityError("Features must be immutable sets of nonempty string IDs.")

    @property
    def top_four(self) -> bool:
        """Fourth place counts as top four; fifth place does not."""
        return self.placement <= 4


def parse_ranked_match(payload: dict) -> list[ParticipantRecord]:
    """Accept a complete, eight-player standard-ranked match or reject it.

    Missing units/traits are treated as unavailable data, never as an empty board.
    Empty lists also fail this initial quality gate. Numeric-only item payloads
    require a later version-aware mapping and are not silently discarded here.
    """
    if not isinstance(payload, dict):
        raise DataQualityError("Match payload must be an object.")
    info = payload.get("info")
    metadata = payload.get("metadata")
    if not isinstance(info, dict) or not isinstance(metadata, dict):
        raise DataQualityError("Missing match info or metadata.")
    if info.get("queue_id") != 1100:
        raise DataQualityError("Not a standard-ranked TFT match (queue_id 1100).")
    match_id = metadata.get("match_id")
    if not isinstance(match_id, str) or not match_id:
        raise DataQualityError("Missing match ID.")
    participants = info.get("participants")
    if not isinstance(participants, list) or len(participants) != 8:
        raise DataQualityError("Expected exactly eight participant records.")
    records = []
    for participant in participants:
        if not isinstance(participant, dict):
            raise DataQualityError("Invalid participant object.")
        traits, units = participant.get("traits"), participant.get("units")
        if not isinstance(traits, list) or not traits:
            raise DataQualityError("Missing or empty traits; cannot establish trait presence.")
        if not isinstance(units, list) or not units:
            raise DataQualityError("Missing or empty units; cannot establish final board.")
        active_traits, items = set(), set()
        for trait in traits:
            if (not isinstance(trait, dict) or not isinstance(trait.get("name"), str)
                    or not trait["name"].strip()):
                raise DataQualityError("Trait lacks a valid name.")
            # Riot can omit zero-valued fields. Missing tier_current means inactive.
            tier = trait.get("tier_current", 0)
            if type(tier) is not int or tier < 0:
                raise DataQualityError("Invalid trait activation tier.")
            if tier > 0:
                active_traits.add(trait["name"])
        for unit in units:
            if not isinstance(unit, dict):
                raise DataQualityError("Invalid unit object.")
            names = unit.get("itemNames", [])
            if not isinstance(names, list) or any(not isinstance(x, str) or not x for x in names):
                raise DataQualityError("Invalid itemNames list.")
            numeric_items = unit.get("items", [])
            if numeric_items and not names:
                raise DataQualityError("Numeric item IDs have no itemNames; mapping is needed.")
            items.update(names)
        records.append(
            ParticipantRecord(match_id, participant.get("placement"), frozenset(active_traits), frozenset(items))
        )
    if sorted(record.placement for record in records) != list(range(1, 9)):
        raise DataQualityError("A standard-ranked match must contain placements 1 through 8 exactly once.")
    return records
