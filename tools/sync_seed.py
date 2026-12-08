"""Regenerate studio/seed.js from game/audio/events.json + cues.json (run after editing either)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bank = json.loads((ROOT/'game/audio/events.json').read_text())
cues = json.loads((ROOT/'game/audio/cues.json').read_text())['cues']
(ROOT/'studio/seed.js').write_text('window.MIA_SEED = '+json.dumps(
    dict(bank=bank, cues=cues), ensure_ascii=False, separators=(',', ':'))+';\n')
print('seed.js updated')
