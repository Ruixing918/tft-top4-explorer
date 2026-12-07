"""Verified unit-loadout companion files bound to an existing board snapshot."""

import hashlib
import json
from pathlib import Path

from .builds import ChampionBoard
from .snapshot import load_snapshot
from .storage import canonical_bytes, payload_digest, write_bytes_atomic, write_json_atomic


def normalize_units(payload):
    """Group copies by champion on one board while retaining each copy's items."""
    records=[]
    for board in payload['info']['participants']:
        groups={}
        for unit in board['units']:
            champion=unit.get('character_id')
            if not isinstance(champion,str) or not champion.strip():
                raise ValueError('Missing unit character_id; cannot assign equipment.')
            items=unit.get('itemNames',[])
            if not isinstance(items,list) or any(not isinstance(x,str) or not x.strip() for x in items):
                raise ValueError('Invalid unit equipment.')
            groups.setdefault(champion,set()).add(frozenset(items))
        for champion,loadouts in sorted(groups.items()):
            records.append(ChampionBoard(payload['metadata']['match_id'],board['placement'],champion,
                                         tuple(sorted(loadouts,key=lambda items:tuple(sorted(items))))))
    return tuple(records)


def _totals(records):
    totals={}
    for record in records:
        entry=totals.setdefault(record.champion,{'sample_count':0,'top4_count':0,'placement_sum':0})
        entry['sample_count']+=1
        entry['top4_count']+=int(record.placement<=4)
        entry['placement_sum']+=record.placement
    return totals


def freeze_units(snapshot_dir,raw_dir):
    """Enrich exactly the accepted matches, rejecting changed raw responses."""
    snapshot_dir,raw_dir=Path(snapshot_dir),Path(raw_dir)
    dataset=load_snapshot(snapshot_dir)
    if (snapshot_dir/'units.jsonl').exists() or (snapshot_dir/'unit_manifest.json').exists():
        raise ValueError('Unit snapshot already exists; use a fresh snapshot directory.')
    records=[]
    for match_id,source in sorted(dataset.manifest['source_matches'].items()):
        payload=json.loads((raw_dir/(match_id+'.json')).read_text(encoding='utf-8'))
        if payload_digest(payload)!=source['canonical_raw_sha256']:
            raise ValueError('Raw response changed since board snapshot was frozen.')
        records.extend(normalize_units(payload))
    encoded=b''.join(canonical_bytes({'match_id':r.match_id,'placement':r.placement,'champion':r.champion,
                   'loadouts':[sorted(items) for items in r.loadouts]}) for r in records)
    manifest={'schema_version':1,'board_records_sha256':dataset.manifest['records_sha256'],
              'units_sha256':hashlib.sha256(encoded).hexdigest(),'record_count':len(records),
              'expected_champion_totals':_totals(records),
              'normalization':'one_champion_per_board_preserving_copy_loadouts_v1'}
    write_bytes_atomic(snapshot_dir/'units.jsonl',encoded)
    write_json_atomic(snapshot_dir/'unit_manifest.json',manifest)
    load_units(snapshot_dir,dataset)
    return manifest


def load_units(snapshot_dir,dataset=None):
    """Load offline, checking parent hash, complete board coverage and item unions."""
    snapshot_dir=Path(snapshot_dir)
    dataset=dataset or load_snapshot(snapshot_dir)
    manifest=json.loads((snapshot_dir/'unit_manifest.json').read_text(encoding='utf-8'))
    if (manifest.get('schema_version')!=1 or manifest.get('normalization')!='one_champion_per_board_preserving_copy_loadouts_v1'
        or manifest.get('board_records_sha256')!=dataset.manifest['records_sha256']):
        raise ValueError('Unit snapshot belongs to a different board dataset or schema.')
    encoded=(snapshot_dir/'units.jsonl').read_bytes()
    if hashlib.sha256(encoded).hexdigest()!=manifest.get('units_sha256'):
        raise ValueError('Unit snapshot SHA-256 mismatch.')
    records=[]
    seen=set()
    board_items={}
    for line in encoded.decode('utf-8').splitlines():
        row=json.loads(line)
        groups=row['loadouts']
        if not isinstance(groups,list) or not groups or any(not isinstance(group,list) or
            any(not isinstance(x,str) or not x.strip() for x in group) or len(group)!=len(set(group)) for group in groups):
            raise ValueError('Invalid serialized unit loadout.')
        record=ChampionBoard(row['match_id'],row['placement'],row['champion'],tuple(frozenset(x) for x in groups))
        identity=(record.match_id,record.placement,record.champion)
        if identity in seen:
            raise ValueError('Duplicate champion-board identity.')
        seen.add(identity)
        board_items.setdefault(identity[:2],set()).update(set().union(*record.loadouts))
        records.append(record)
    expected={(r.match_id,r.placement):set(r.items) for r in dataset.records}
    if board_items!=expected:
        raise ValueError('Unit equipment or board coverage disagrees with parent snapshot.')
    if manifest.get('record_count')!=len(records) or manifest.get('expected_champion_totals')!=_totals(records):
        raise ValueError('Unit reference totals disagree with records.')
    return tuple(records),manifest
