"""Hand-calculated fixtures catch equipment placed on the wrong champion/copy."""

import pytest

from tft_explorer.builds import ChampionBoard,ChampionEngine,ScanChampionEngine


@pytest.fixture
def units():
    return (
        ChampionBoard('TEST',1,'A',(frozenset({'X','Y'}),)),
        ChampionBoard('TEST',2,'A',(frozenset({'X'}),frozenset({'Y'}))),
        ChampionBoard('TEST',2,'B',(frozenset({'X','Y'}),)),
        ChampionBoard('TEST',3,'A',(frozenset({'Y'}),)),
        ChampionBoard('TEST',4,'A',(frozenset({'X','Z'}),)),
        ChampionBoard('TEST',5,'A',(frozenset({'X','Y'}),frozenset({'X','Y'}))),
        ChampionBoard('TEST',6,'A',(frozenset(),)),
    )


def test_champion_and_item_filters_do_not_mix_other_champions_or_copies(units):
    engine,scan=ChampionEngine(units),ScanChampionEngine(units)
    assert engine.select('A',('X','Y'))==scan.select('A',('X','Y'))==frozenset({0,5})
    assert engine.summary('A',('X','Y')).sample_count==2
    assert engine.summary('A',('X','Y')).top4_count==1
    assert engine.summary('A',('X','Y')).average_placement==3
    # A union-of-loadouts implementation would incorrectly include placement 2.
    assert 1 not in engine.select('A',('X','Y'))
    assert engine.select('B',('X','Y'))==frozenset({2})


@pytest.mark.parametrize('engine_class',[ChampionEngine,ScanChampionEngine])
def test_conditional_recommendation_sorts_exact_average_and_excludes_selected(units,engine_class):
    engine=engine_class(units)
    rows=engine.recommend('A',{'X','Y','Z'},equipped='X',minimum=1)
    assert [row.identifier for row in rows]==['Y','Z']
    assert rows[0].summary.sample_count==2
    assert rows[0].summary.average_placement==3
    assert rows[0].cohort_size==4
    assert engine.recommend('A',{'X','Y','Z'},equipped='X',minimum=5)==()
    assert engine.recommend('UNKNOWN',{'X'},minimum=1)==()


def test_candidate_support_applies_to_the_combination_not_its_global_presence(units):
    engine=ChampionEngine(units)
    assert engine.summary('A',('Y',)).sample_count==4
    assert engine.recommend('A',{'Y'},equipped='X',minimum=3)==()


def test_allowed_group_and_top_five_are_enforced_after_sorting():
    records=tuple(ChampionBoard(f'TEST{i}',8-i,'A',(frozenset({f'I{i}'}),)) for i in range(7))
    engine=ChampionEngine(records)
    rows=engine.recommend('A',{f'I{i}' for i in range(7)},minimum=1)
    assert [row.identifier for row in rows]==['I6','I5','I4','I3','I2']
    assert [row.identifier for row in engine.recommend('A',{'I0','I1'},minimum=1)]==['I1','I0']


def test_champion_engine_preserves_postings_and_rejects_duplicate_boards(units):
    engine=ChampionEngine(units)
    original=engine.postings[('A','X')]
    engine.select('A',('X','Y'))
    assert engine.postings[('A','X')]==original
    with pytest.raises(ValueError,match='Duplicate'):
        ChampionEngine(units+(units[0],))


def test_champion_ranking_uses_board_counts_not_unit_copy_counts(units):
    rows=ChampionEngine(units).rank_champions({'A','B'},minimum=1,order='average_placement')
    assert [row.identifier for row in rows]==['B','A']
    assert rows[1].summary.sample_count==6


def test_equipment_eval_passes_and_rejects_cross_copy_union(units,monkeypatch):
    from tft_explorer import build_evaluation
    from tft_explorer.taxonomy import GameTaxonomy
    taxonomy=GameTaxonomy({'ordinary_items':['X','Y'],'artifact_items':['Z'],'regular_traits':[]})
    assert build_evaluation.verify_builds(units,taxonomy)['status']=='passed'

    class MergesCopies(ChampionEngine):
        def select(self,champion,items=()):
            return frozenset(i for i,record in enumerate(self.records) if record.champion==champion
                             and set(items)<=set().union(*record.loadouts))

    monkeypatch.setattr(build_evaluation,'ChampionEngine',MergesCopies)
    with pytest.raises(ValueError,match='different observations'):
        build_evaluation.verify_builds(units,taxonomy)


@pytest.mark.parametrize('engine_class',[ChampionEngine,ScanChampionEngine])
def test_change_uses_the_current_champion_and_equipped_item_baseline(units,engine_class):
    engine=engine_class(units)
    rows=engine.recommend('A',{'X','Y','Z'},equipped='X',minimum=1,order_by='rate_difference')
    assert [row.identifier for row in rows]==['Z','Y']
    assert rows[0].baseline.sample_count==4
    assert rows[0].baseline.top4_count==3
    assert rows[0].rate_difference==pytest.approx(.25)
    assert rows[1].rate_difference==pytest.approx(-.25)
    assert rows[0].to_dict()['top4_rate_difference']==pytest.approx(.25)
    unfiltered=engine.recommend('A',{'X'},minimum=1)[0]
    assert unfiltered.baseline.sample_count==6
    assert unfiltered.rate_difference==pytest.approx(.75-4/6)


@pytest.mark.parametrize('engine_class',[ChampionEngine,ScanChampionEngine])
def test_ten_sample_default_and_opt_in_five_sample_floor(engine_class):
    records=tuple(ChampionBoard(f'TEST{i}',1 if i<5 else 6,'A',
                 (frozenset({'RARE','COMMON'} if i<5 else {'COMMON'}),)) for i in range(10))
    engine=engine_class(records)
    assert [r.identifier for r in engine.recommend('A',{'RARE','COMMON'})]==['COMMON']
    assert [r.identifier for r in engine.recommend('A',{'RARE','COMMON'},minimum=5)]==['RARE','COMMON']
    assert engine.recommend('A',{'RARE'},minimum=6)==()


@pytest.mark.parametrize('engine_class',[ChampionEngine,ScanChampionEngine])
def test_reverse_item_query_counts_actual_carriers_once_per_board(units,engine_class):
    engine=engine_class(units)
    rows=engine.carriers('X',{'A','B'},minimum=1)
    assert [row.identifier for row in rows]==['B','A']
    assert rows[1].summary.sample_count==4
    assert rows[1].summary.average_placement==3
    assert rows[1].summary.top4_rate==.75
    assert rows[1].cohort_size==4  # A and B share the same placement-2 board
    assert [row.identifier for row in engine.carriers('X',{'A','B'})]==['A']
    assert [row.identifier for row in engine.carriers('X',{'A','B'},minimum=1,order_by='sample_count')]==['A','B']
    assert engine.carriers('Z',{'B'},minimum=1)==()  # Z on A cannot make B a holder
    assert engine.carriers('UNKNOWN',{'A','B'},minimum=1)==()


def test_reverse_postings_are_immutable_and_queries_leave_them_unchanged(units):
    engine=ChampionEngine(units)
    before=engine.item_postings['X']
    engine.carriers('X',{'A','B'},minimum=1)
    assert before==engine.item_postings['X']
    with pytest.raises(TypeError):
        engine.item_postings['X']=frozenset()
