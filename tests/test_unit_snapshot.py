"""Unit companions preserve equipment ownership and fail on altered provenance."""

import json
import zipfile

import pytest

from tft_explorer.collection import BatchCollector
from tft_explorer.scope import AnalysisScope
from tft_explorer.snapshot import freeze_snapshot,load_snapshot,package_snapshot
from tft_explorer.storage import write_json_atomic
from tft_explorer.unit_snapshot import freeze_units,load_units,normalize_units
from test_collection import FakeClient,scoped_match


@pytest.fixture
def unit_case(tmp_path,scoped_match):
    raw,state,snapshot=(tmp_path/name for name in ('raw','state','snapshot'))
    BatchCollector(FakeClient({'NA1_TEST_A':scoped_match}),AnalysisScope(),raw,state).run(target=1,riot_id='Test#NA1')
    freeze_snapshot(raw,state,snapshot)
    freeze_units(snapshot,raw)
    return raw,snapshot


def test_raw_normalization_retains_multiple_copies_separately(scoped_match):
    scoped_match['info']['participants'][0]['units']=[
        {'character_id':'A','itemNames':['X','X']},{'character_id':'A','itemNames':['Y']},
        {'character_id':'B','itemNames':['X','Y']},
    ]
    a=next(r for r in normalize_units(scoped_match) if r.placement==1 and r.champion=='A')
    assert set(a.loadouts)=={frozenset({'X'}),frozenset({'Y'})}


def test_companion_round_trip_and_package_are_complete(unit_case,tmp_path):
    _,snapshot=unit_case
    units,manifest=load_units(snapshot)
    assert len(units)==16 and manifest['record_count']==16
    assert len(load_snapshot(snapshot).records)==8
    archive=tmp_path/'complete.zip'
    package_snapshot(snapshot,archive)
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist())=={'manifest.json','records.jsonl','unit_manifest.json','units.jsonl'}
    with pytest.raises(ValueError,match='already exists'):
        freeze_units(snapshot,unit_case[0])


def test_units_file_and_parent_hash_are_checked(unit_case):
    _,snapshot=unit_case
    manifest=json.loads((snapshot/'unit_manifest.json').read_text(encoding='utf-8'))
    manifest['board_records_sha256']='OTHER_DATASET'
    write_json_atomic(snapshot/'unit_manifest.json',manifest)
    with pytest.raises(ValueError,match='different board dataset'):
        load_units(snapshot)


def test_freeze_rejects_changed_cached_match(unit_case,tmp_path):
    raw,snapshot=unit_case
    new=tmp_path/'new'
    new.mkdir()
    for name in ('manifest.json','records.jsonl'):
        (new/name).write_bytes((snapshot/name).read_bytes())
    path=raw/'NA1_TEST_A.json'
    payload=json.loads(path.read_text(encoding='utf-8'))
    payload['info']['participants'][0]['units'][0]['itemNames']=['WRONG_OWNER']
    write_json_atomic(path,payload)
    with pytest.raises(ValueError,match='Raw response changed'):
        freeze_units(new,raw)
