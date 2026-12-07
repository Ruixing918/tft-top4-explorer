"""Write private real-data correctness and timing evidence for equipment queries."""

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from tft_explorer.build_evaluation import benchmark_builds,verify_builds
from tft_explorer.taxonomy import GameTaxonomy
from tft_explorer.unit_snapshot import load_units


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,default=Path('data/local/snapshot'))
    parser.add_argument('--output',type=Path,default=Path('output/analysis/champion-builds.json'))
    args=parser.parse_args()
    records,manifest=load_units(args.snapshot)
    taxonomy=GameTaxonomy.from_file(ROOT/'data/catalog/classification.json')
    result={'units_sha256':manifest['units_sha256'],'verification':verify_builds(records,taxonomy)}
    print('Champion scan/index verification passed.',flush=True)
    result['benchmark']=benchmark_builds(records)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print('Saved private equipment evidence to',args.output)
