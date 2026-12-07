"""Finite scan/index evaluations and isolated timing for champion equipment queries."""

import statistics
import time
from itertools import combinations

from .builds import ChampionEngine,ScanChampionEngine


def query_cases(engine):
    """Every champion, spread rare/common items, and actual same-copy pairs."""
    cases=[]
    for champion in engine.champions():
        cases.extend([(champion,()),(champion,('__UNKNOWN_ITEM__',))])
        items=sorted((item for champ,item in engine.postings if champ==champion and item is not None),
                     key=lambda item:(len(engine.postings[(champion,item)]),item))
        chosen=items if len(items)<=8 else [items[i*(len(items)-1)//7] for i in range(8)]
        cases.extend((champion,(item,)) for item in chosen)
        pairs=set()
        for position in sorted(engine.select(champion)):
            for loadout in engine.records[position].loadouts:
                pairs.update(combinations(sorted(loadout),2))
            if len(pairs)>=4:
                break
        cases.extend((champion,pair) for pair in sorted(pairs)[:4])
    return tuple(dict.fromkeys(cases))


def verify_builds(records,taxonomy):
    indexed,scan=ChampionEngine(records),ScanChampionEngine(records)
    cases=query_cases(indexed)
    for champion,items in cases:
        if indexed.select(champion,items)!=scan.select(champion,items):
            raise ValueError('Champion index and scan selected different observations.')
        if indexed.summary(champion,items)!=scan.summary(champion,items):
            raise ValueError('Champion index and scan statistics differ.')
    champions=indexed.champions()
    sampled=champions if len(champions)<=12 else tuple(champions[i*(len(champions)-1)//11] for i in range(12))
    checks=0
    for champion in sampled:
        ordinary=sorted(taxonomy.ordinary,key=lambda item:(-len(indexed.select(champion,(item,))),item))
        equipped=ordinary[0] if ordinary else None
        for allowed in (taxonomy.ordinary,taxonomy.artifacts):
            for current in (None,equipped):
                for minimum in (5,10):
                    for order in ('average_placement','rate_difference'):
                        options=dict(minimum=minimum,order_by=order)
                        if indexed.recommend(champion,allowed,current,**options)!=scan.recommend(champion,allowed,current,**options):
                            raise ValueError('Equipment recommendation order differs from independent scan.')
                        checks+=1
    carrier_checks=0
    for artifact in sorted(taxonomy.artifacts):
        for minimum in (1,3,10):
            for order in ('average_placement','top4_rate','sample_count'):
                options=dict(minimum=minimum,order_by=order)
                if indexed.carriers(artifact,champions,**options)!=scan.carriers(artifact,champions,**options):
                    raise ValueError('Artifact carrier ranking differs from independent scan.')
                carrier_checks+=1
    return {'status':'passed','champion_count':len(champions),'query_checks':len(cases),'carrier_checks':carrier_checks,
            'recommendation_checks':checks,'limits':'finite rare/common singles and same-copy pairs; both support floors and mean/change orders checked for up to 12 spread champions'}


def benchmark_builds(records,repeats=3):
    records=tuple(records)
    full=ChampionEngine(records)
    cases=query_cases(full)
    cases=tuple(cases[i*(len(cases)-1)//31] for i in range(min(32,len(cases)))) if len(cases)>32 else cases
    matches=sorted({r.match_id for r in records})
    results=[]
    for match_count in sorted({max(1,len(matches)//4),max(1,len(matches)//2),len(matches)}):
        selected=set(matches[:match_count])
        subset=tuple(r for r in records if r.match_id in selected)
        timings={'index_build':[],'scan_build':[],'index_queries':[],'scan_queries':[]}
        for repetition in range(repeats):
            started=time.perf_counter(); indexed=ChampionEngine(subset)
            timings['index_build'].append((time.perf_counter()-started)*1000)
            started=time.perf_counter(); scan=ScanChampionEngine(subset)
            timings['scan_build'].append((time.perf_counter()-started)*1000)
            for champion,items in cases:
                if indexed.summary(champion,items)!=scan.summary(champion,items):
                    raise ValueError('Benchmark inputs disagree.')
            order=[(indexed,'index_queries'),(scan,'scan_queries')]
            if repetition%2:order.reverse()
            for engine,key in order:
                for champion,items in cases:engine.summary(champion,items)
                started=time.perf_counter()
                for champion,items in cases:engine.summary(champion,items)
                timings[key].append((time.perf_counter()-started)*1000)
        results.append({'matches':match_count,'player_boards':match_count*8,'champion_boards':len(subset),
                        'query_count':len(cases),**{key+'_ms':statistics.median(value) for key,value in timings.items()}})
    return {'repeats':repeats,'results':results,'method':'same query mix at each complete-match prefix; median warm batches; construction reported separately; no result cache'}
