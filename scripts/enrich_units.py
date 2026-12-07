"""Add actual per-champion loadouts to a frozen snapshot, without API calls."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from tft_explorer.unit_snapshot import freeze_units


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,default=Path('data/local/snapshot'))
    parser.add_argument('--raw-dir',type=Path,default=Path('data/raw'))
    args=parser.parse_args()
    result=freeze_units(args.snapshot,args.raw_dir)
    print('Unit loadouts verified:',result['record_count'],'champion-board observations.')
