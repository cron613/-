#!/usr/bin/env python3
"""JSON-in / JSON-out interface for external automation. Python 3.9+."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'game/python-packages'))
from mia_cue.director import DirectorDocument
from mia_cue.director_ai import DirectorAI, action_schema


def write_atomic(path, document):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.mia-director-', suffix='.json', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(document, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write('\n')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('inspect', 'schema', 'apply', 'validate'))
    parser.add_argument('--input', default=str(ROOT / 'game/mia_director/director.json'))
    parser.add_argument('--request', help='actions JSON file, or - for stdin')
    parser.add_argument('--output', help='Write applied document here; omission never writes a file')
    parser.add_argument('--scene')
    parser.add_argument('--assets-root', default=str(ROOT / 'game'))
    args = parser.parse_args()
    try:
        if args.action == 'schema':
            result = {'ok': True, 'action_schema': action_schema()}
        else:
            source = json.loads(Path(args.input).read_text(encoding='utf-8-sig'))
            model = DirectorDocument(source)
            game = Path(args.assets_root).resolve()
            images = [p.relative_to(game).as_posix() for p in game.rglob('*') if p.is_file() and p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp') and not p.relative_to(game).parts[0] in ('gui', 'tl')]
            api = DirectorAI(model, images)
            if args.action in ('inspect', 'validate'):
                result = api.inspect(args.scene)
            else:
                if not args.request:
                    raise ValueError('apply에는 --request 파일 또는 --request - 가 필요합니다.')
                raw = sys.stdin.read() if args.request == '-' else Path(args.request).read_text(encoding='utf-8-sig')
                result = api.apply(json.loads(raw))
                if result['ok'] and args.output and not result['dry_run']:
                    write_atomic(args.output, result['document'])
                    result.update(persisted=True, saved_to=str(Path(args.output).resolve()))
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        return 0 if result['ok'] else 2
    except (ValueError, OSError, TypeError) as exc:
        print(json.dumps({'ok': False, 'applied': False, 'persisted': False,
                          'error': {'code': 'CLI_ERROR', 'message': str(exc)}}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
