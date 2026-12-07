"""Rebuild conservative item/trait groups solely from the complete public catalog."""

import json
from pathlib import Path


def main():
    catalog=json.loads(Path('data/catalog/features.json').read_text(encoding='utf-8'))
    ordinary='''AdaptiveHelm ArchangelsStaff Bloodthirster BlueBuff BrambleVest Crownguard
    Deathblade DragonsClaw EdgeOfNight Evenshroud GargoyleStoneplate GiantSlayer
    GuinsoosRageblade HandOfJustice HextechGunblade InfinityEdge IonicSpark JeweledGauntlet
    KrakensFury LastWhisper Morellonomicon NashorsTooth ProtectorsVow Quicksilver
    RabadonsDeathcap RedBuff SpearOfShojin SpiritVisage SteadfastHeart SteraksGage
    StrikersFlail SunfireCape ThiefsGloves TitansResolve VoidStaff WarmogsArmor'''.split()
    ordinary={'DA_'+name for name in ordinary}
    assert ordinary <= catalog['items'].keys()
    artifacts={key for key in catalog['items'] if key.startswith(('DA_Artifact_','DA_Item_Artifact_'))}
    solo={key for key in catalog['traits'] if key.endswith('_UniqueTrait') or key.startswith('DA_Seraphine19_')}
    special={'DA_MysticInstrument19'}
    payload={
        'schema_version':1,'release':catalog['release'],
        'sources':[
            'https://developer.riotgames.com/docs/tft#data-dragon',
            'https://teamfighttactics.leagueoflegends.com/en-sg/news/media/tft-set-19-prismatic-tour-overview/',
            'https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-1/',
            'https://lolchess.gg/items/set19/guide?hl=en&type=support',
        ],
        'ordinary_items':sorted(ordinary),'artifact_items':sorted(artifacts),
        'regular_traits':sorted(catalog['traits'].keys()-solo-special),
        'excluded_unique_traits':sorted(solo),'excluded_special_traits':sorted(special),
        'excluded_items':{},
    }
    for key in sorted(catalog['items'].keys()-ordinary-artifacts):
        if 'Radiant' in key: reason='radiant'
        elif 'Emblem' in key: reason='emblem'
        elif 'Component_' in key: reason='component'
        elif key in {'DA_ChaliceOfPower','DA_RanduinsOmen','DA_ZekesHerald','DA_ZZRotPortal'}: reason='support'
        elif key.startswith('DA_Tacticians'): reason='team_size_utility'
        else: reason='consumable_or_set_specific'
        payload['excluded_items'][key]=reason
    Path('data/catalog/classification.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('Public classification:',len(ordinary),'ordinary items,',len(artifacts),'artifacts,',len(payload['regular_traits']),'regular traits.')


if __name__=='__main__':
    main()
