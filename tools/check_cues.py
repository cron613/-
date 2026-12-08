"""Validate the registry and audio paths without Ren'Py. stdlib only."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'game' / 'python-packages'))
from mia_cue.engine import normalize, CueError


def main():
    parser = argparse.ArgumentParser(description='CUE catalogue and file validation')
    parser.add_argument('--strict', action='store_true', help='Fail also for absent story assets')
    parser.add_argument('--game', type=Path, default=ROOT/'game')
    args = parser.parse_args()
    try:
        doc = json.loads((args.game/'audio'/'cues.json').read_text(encoding='utf-8-sig'))
        if doc.get('schema') != 1 or not isinstance(doc.get('cues'), dict):
            raise CueError('schema must be 1, cues must be an object')
        cues = {k: normalize(k, v) for k, v in doc['cues'].items()}
    except Exception as e:
        print('INVALID:', e); return 2
    missing = 0
    for k, d in sorted(cues.items()):
        primary = [p for p in d['files'] if (args.game/p).is_file()]
        fallback = [p for p in d['fallback'] if (args.game/p).is_file()]
        ok = primary or fallback
        if not ok: missing += 1
        print(('%-8s %-24s %s') % ('OK' if primary else 'FALLBACK' if fallback else 'MISSING', k, ', '.join(ok or d['files'])))
    print('%d CUE; %d playable; %d missing' % (len(cues), len(cues)-missing, missing))
    return 1 if args.strict and missing else 0


if __name__ == '__main__': sys.exit(main())
