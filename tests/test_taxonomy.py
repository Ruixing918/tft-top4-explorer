"""Public allowlists exclude solo traits and every non-requested item family."""

import json
from pathlib import Path

from tft_explorer.analysis import FeatureKey
from tft_explorer.catalog import is_unique_trait
from tft_explorer.taxonomy import GameTaxonomy

ROOT=Path(__file__).resolve().parent.parent


def test_all_public_items_are_classified_without_unknown_becoming_ordinary():
    public=json.loads((ROOT/'data/catalog/features.json').read_text(encoding='utf-8'))
    groups=json.loads((ROOT/'data/catalog/classification.json').read_text(encoding='utf-8'))
    taxonomy=GameTaxonomy(groups)
    assert taxonomy.ordinary | taxonomy.artifacts | groups['excluded_items'].keys()==public['items'].keys()
    for identifier in ('DA_GuinsoosRagebladeRadiant','DA_Arcanist19_Emblem','DA_Component_BFSword','DA_ChaliceOfPower','DA_TacticiansCrown','UNKNOWN'):
        assert taxonomy.item_group(identifier) is None
    assert taxonomy.item_group('DA_GuinsoosRageblade')=='ordinary'
    assert taxonomy.item_group('DA_Item_Artifact_TalismanOfAscension')=='artifact'


def test_seraphine_and_all_unique_traits_are_excluded_from_regular_group():
    taxonomy=GameTaxonomy.from_file(ROOT/'data/catalog/classification.json')
    public=json.loads((ROOT/'data/catalog/features.json').read_text(encoding='utf-8'))
    for identifier in public['traits']:
        if is_unique_trait(FeatureKey('trait',identifier)):
            assert identifier not in taxonomy.traits
    assert 'DA_Seraphine19_SuperstarTrait' not in taxonomy.traits
    assert 'DA_Frontman19' in taxonomy.traits
