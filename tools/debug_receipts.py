"""Inspect pipeline run receipts (debug helper)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, '.')
ROOT = Path('.')
RUN = "20261220T154254Z"


def main():
    run_dir = ROOT / "output" / "runs" / RUN

    for stage in ['decode', 'draft', 'list', 'design', 'aggregate']:
        receipt = run_dir / 'receipts' / f'{stage}.json'
        if not receipt.exists():
            print(f'{stage}: NO RECEIPT')
            continue
        data = json.loads(receipt.read_text(encoding='utf-8'))
        ev = data.get('evidence', [])
        confirmed = data.get('confirmed')
        dry_run = data.get('dry_run')
        # Show first evidence path as stored
        first_ev = ev[0] if ev else 'NONE'
        # Try resolving as run_state.py does: run_dir / e
        if ev:
            p = run_dir / ev[0]
            exists = p.exists()
            p2 = ROOT / "output" / "runs" / RUN / ev[0]
            exists2 = p2.exists()
        else:
            exists = exists2 = False
        print(f'{stage}: confirmed={confirmed} dry_run={dry_run} '
              f'ev[0]={first_ev!r} exists={exists} exists2={exists2}')


if __name__ == "__main__":
    main()
