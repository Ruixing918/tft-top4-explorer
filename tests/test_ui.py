"""Player-facing rankings/build flows use explicitly invented complete matches."""

import hashlib
import os
from pathlib import Path

import pytest

pytest.importorskip('streamlit',reason='Install requirements.txt for UI tests')
from streamlit.testing.v1 import AppTest
from tft_explorer.models import ParticipantRecord
from tft_explorer.scope import AnalysisScope
from tft_explorer.snapshot import feature_totals
from tft_explorer.storage import canonical_bytes,write_json_atomic

APP=Path(__file__).resolve().parent.parent/'app.py'
AHRI='DA_19_Ahri'
X,Y,Z='DA_Deathblade','DA_GuinsoosRageblade','DA_WarmogsArmor'
ART='DA_Artifact_BlightingJewel'


@pytest.fixture
def ui_snapshot(tmp_path,monkeypatch):
    snapshot=tmp_path/'snapshot'
    snapshot.mkdir()
    rows,unit_rows,boards=[],[],[]
    gear=[{X,Y},{X,Y},{Y},{X,ART},{X,Z},{Z},{Z},{Y}]
    for match in range(40):
        mid=f'NA1_TEST_UI_{match}'
        for rank,items in enumerate(gear,1):
            items=items|({'DA_SpiritVisage'} if rank==6 and match<5 else set())
            traits=frozenset({'DA_Frontman19','DA_Rakan19_UniqueTrait','DA_Seraphine19_SuperstarTrait'})
            all_items=frozenset(items|{Z})
            boards.append(ParticipantRecord(mid,rank,traits,all_items))
            rows.append({'record_id':f'{mid}:{rank}','match_id':mid,'placement':rank,
                         'active_traits':sorted(traits),'items':sorted(all_items),'game_datetime':1796342400000,
                         'queue_id':1100,'set_number':19,'reported_version':'TEST_UI_ONLY'})
            for champion,loadout in ((AHRI,items),('DA_Garen19',{Z})):
                unit_rows.append({'match_id':mid,'placement':rank,'champion':champion,'loadouts':[sorted(loadout)]})
    encoded=b''.join(canonical_bytes(row) for row in rows)
    records_hash=hashlib.sha256(encoded).hexdigest()
    (snapshot/'records.jsonl').write_bytes(encoded)
    write_json_atomic(snapshot/'manifest.json',{
        'schema_version':1,'data_kind':'real_api_snapshot','normalization':'per_board_feature_presence_v1',
        'scope':AnalysisScope().to_dict(),'records_file':'records.jsonl','records_sha256':records_hash,
        'source_matches':{f'NA1_TEST_UI_{i}':{} for i in range(40)},'match_count':40,'record_count':320,
        'top4_count':160,'expected_feature_totals':feature_totals(boards),
    })
    unit_bytes=b''.join(canonical_bytes(row) for row in unit_rows)
    (snapshot/'units.jsonl').write_bytes(unit_bytes)
    write_json_atomic(snapshot/'unit_manifest.json',{
        'schema_version':1,'normalization':'one_champion_per_board_preserving_copy_loadouts_v1',
        'board_records_sha256':records_hash,'units_sha256':hashlib.sha256(unit_bytes).hexdigest(),
        'record_count':640,'expected_champion_totals':{
            key:{'sample_count':320,'top4_count':160,'placement_sum':1440} for key in (AHRI,'DA_Garen19')},
    })
    monkeypatch.setenv('TFT_SNAPSHOT_DIR',str(snapshot))
    monkeypatch.setenv('TFT_UI_LANG','en')
    monkeypatch.delenv('RIOT_API_KEY',raising=False)
    return snapshot


def test_missing_data_has_one_actionable_message_and_no_fake_results(tmp_path,monkeypatch):
    monkeypatch.setenv('TFT_SNAPSHOT_DIR',str(tmp_path/'missing'))
    monkeypatch.setenv('TFT_UI_LANG','en')
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    assert not app.exception and 'Import the complete data package' in app.error[0].value
    assert len(app.dataframe)==0


def test_rank_categories_filter_solo_traits_and_equipment_families(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    assert not app.exception and len(app.dataframe)==1
    assert set(app.dataframe[0].value['Name'])=={'Ahri','Garen'}
    app.radio(key='rank_category').set_value('trait').run()
    assert list(app.dataframe[0].value['Name'])==['Frontman']
    app.radio(key='rank_category').set_value('ordinary').run()
    assert set(app.dataframe[0].value['Name'])=={'Deathblade',"Guinsoo's Rageblade","Warmog's Armor"}
    app.radio(key='rank_category').set_value('artifact').run()
    assert list(app.dataframe[0].value['Name'])==['Blighting Jewel']
    app.number_input(key='rank_min_samples').set_value(50).run()
    assert len(app.dataframe)==0


def test_same_champion_recommendations_and_optional_item_pairings(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    app.radio(key='mode').set_value('builds').run()
    assert len(app.dataframe)==0  # choose a champion first
    app.selectbox(key='build_champion').set_value(AHRI).run()
    assert not app.exception and len(app.dataframe)==1
    assert list(app.dataframe[0].value['Name'])==['Deathblade',"Guinsoo's Rageblade","Warmog's Armor"]
    assert list(app.dataframe[0].value['Average placement'])==pytest.approx([3,3.5,6])
    app.selectbox(key='build_equipped').set_value(X).run()
    normal=app.dataframe[0].value
    assert list(normal['Name'])==["Guinsoo's Rageblade","Warmog's Armor"]
    assert list(normal['Average placement'])==pytest.approx([1.5,5])
    assert list(normal['Samples'])==[80,40]
    assert list(normal['Top-four change (pp)'])==pytest.approx([25,-75])
    assert len(app.tabs)==0
    # Warmog on Garen must not contribute to Ahri's conditional equipment count.
    assert not any('Reference top-four rate' in caption.value for caption in app.caption)


def test_zero_sample_pair_falls_back_without_relabeling_single_items_as_pairs(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    app.radio(key='mode').set_value('builds').run()
    app.selectbox(key='build_champion').set_value(AHRI).run()
    app.selectbox(key='build_equipped').set_value('DA_BlueBuff').run()
    assert not app.exception and len(app.dataframe)==1
    assert app.selectbox(key='build_equipped').value=='DA_BlueBuff'
    assert any('Not enough data for this pairing' in info.value for info in app.info)
    assert any('Single-item reference' in value.value for value in app.markdown)
    table=app.dataframe[0].value
    assert list(table['Samples'])==[160,160,120]
    assert list(table['Top-four change (pp)'])==pytest.approx([25,25,-50])
    assert not any('not currently recommended for crafting' in info.value for info in app.info)


def test_small_sample_toggle_and_change_order_are_applied(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    app.radio(key='mode').set_value('builds').run()
    app.selectbox(key='build_champion').set_value(AHRI).run()
    assert 'Spirit Visage' not in set(app.dataframe[0].value['Name'])
    app.checkbox(key='build_small').check().run()
    table=app.dataframe[0].value
    rare=table[table['Name']=='Spirit Visage'].iloc[0]
    assert rare['Samples']==5 and rare['Sample']=='Small sample'
    app.selectbox(key='build_order').set_value('rate_difference').run()
    assert not app.exception
    changes=list(app.dataframe[0].value['Top-four change (pp)'])
    assert changes==sorted(changes,reverse=True)


def test_artifact_to_carrier_query_and_language_state(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    app.radio(key='mode').set_value('artifacts').run()
    assert not app.exception and len(app.dataframe)==0
    app.selectbox(key='artifact_item').set_value(ART).run()
    assert not app.exception
    table=app.dataframe[0].value
    assert list(table['Name'])==['Ahri']
    assert list(table['Samples'])==[40]
    assert list(table['Average placement'])==[4]
    assert 'Top-four change (pp)' not in table.columns
    app.number_input(key='artifact_min_samples').set_value(41).run()
    assert len(app.dataframe)==0
    assert any('Try a lower minimum' in info.value for info in app.info)
    app.selectbox(key='ui_language').set_value('zh').run()
    assert not app.exception
    assert app.radio(key='mode').value=='artifacts'
    assert app.selectbox(key='artifact_item').value==ART
    assert app.number_input(key='artifact_min_samples').value==41


def test_language_preserves_champion_and_equipped_item_without_old_copy(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    app.radio(key='mode').set_value('builds').run()
    app.selectbox(key='build_champion').set_value(AHRI).run()
    app.selectbox(key='build_equipped').set_value(X).run()
    app.checkbox(key='build_small').check().run()
    app.selectbox(key='build_order').set_value('rate_difference').run()
    app.selectbox(key='ui_language').set_value('zh').run()
    assert not app.exception
    assert app.radio(key='mode').value=='builds'
    assert app.selectbox(key='build_champion').value==AHRI
    assert app.selectbox(key='build_equipped').value==X
    assert app.checkbox(key='build_small').value
    assert app.selectbox(key='build_order').value=='rate_difference'
    content='\n'.join(element.value for element in app.markdown)
    for phrase in ('全部阵容','未限定基础条件','准确补丁','方便样本','非随机','因果','DA_','·'):
        assert phrase not in content
    assert '8位玩家' in content and '自定义' in content


def test_unit_file_edit_invalidates_cached_recommendations(ui_snapshot):
    app=AppTest.from_file(str(APP),default_timeout=30).run()
    assert not app.exception and not app.error
    path=ui_snapshot/'units.jsonl'
    info=path.stat()
    before=path.read_bytes()
    changed=before.replace(b'DA_Deathblade',b'DA_DeathbladZ',1)
    assert before!=changed and len(before)==len(changed)
    path.write_bytes(changed)
    os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
    app.run()
    assert not app.exception and 'Unable to read' in app.error[0].value
