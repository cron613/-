"""Check authored chronology and its actual runtime scheduling, not emotion scores."""
import json
import unittest
from pathlib import Path
from test_engine import Backend, Clock
from mia_cue.engine import CueEngine
from mia_cue.events import EventRack, PerceptionDirector

ROOT = Path(__file__).resolve().parents[1]


class SuspenseTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.backend = Clock(), Backend()
        self.doc = json.loads((ROOT/'game/audio/cues.json').read_text())
        self.bank = json.loads((ROOT/'game/audio/events.json').read_text())
        self.backend.files = {p.relative_to(ROOT/'game').as_posix() for p in (ROOT/'game/audio').rglob('*') if p.is_file()}
        self.engine = CueEngine(self.backend, self.clock)
        self.engine.load(self.doc)
        self.rack = EventRack(self.engine)
        self.rack.load(self.bank)
        self.event = self.bank['events']['perception.encounter']

    def advance(self, seconds):
        for _ in range(round(seconds/.01)):
            self.clock.advance(.01);self.engine.tick();self.rack.tick()

    def test_own_steps_stop_before_two_follower_steps(self):
        clips = self.event['clips']
        last_own = max(c['at'] for c in clips if c['id'].startswith('own_'))
        continued = [c for c in clips if c['id'].startswith('follower_') and c['at']>last_own]
        self.assertEqual([c['at'] for c in continued], [9.05,10.0])
        self.assertGreater(continued[0]['at']-last_own, .5)
        # Authored quiet interval: no events, only the corridor room tone held very low
        # (digital zero reads as a dropout on headphones, not as silence).
        quiet = [c for c in clips if c['at']<14.4 and c['at']+c['duration']>12.4]
        self.assertEqual([c['cue'] for c in quiet], ['suspense.air'])
        points = quiet[0]['automation']['gain']['points']
        self.assertTrue(all(0 < v <= .12 for t, v in points if 10.4 <= t <= 14.4))
        self.assertFalse(self.doc['scenes']['corridor'].get('emitters'))

    def test_corridor_uses_new_encounter_and_start_has_no_missing_assets(self):
        director = PerceptionDirector(self.rack)
        director.on_scene('corridor')
        self.assertEqual(self.rack.instances[director.overlay]['name'], 'perception.encounter')
        self.advance(10.3)
        plays = [x for x in self.engine.history if x['kind']=='play']
        self.assertTrue(any(x['cue']=='suspense.other_mid_0' for x in plays))
        self.assertFalse(any(x['kind'] in ('missing','invalid','budget','blocked') for x in self.engine.history))
        self.engine.stop_all()
        self.advance(4)
        self.assertFalse(self.rack.instances)

    def test_encounter_stays_within_physical_sfx_channel_budget(self):
        clips = self.event['clips']
        maximum = max(sum(c['at']<=t<c['at']+c['duration'] for c in clips)
                      for t in [i/100 for i in range(5200)])
        self.assertLessEqual(maximum, 8)
        self.assertEqual(self.bank['default_demo'], 'perception.encounter')
        self.assertEqual(self.event['snapshots'], ['encounter_focus'])

    def test_distance_variants_gain_audible_body_as_they_approach(self):
        assets = json.loads((ROOT/'game/audio/mia_suspense/manifest.json').read_text())['assets']
        for side in (0,1):
            names = ['other_%s_%d'%(position,side) for position in ('far','mid','near','close')]
            levels = [assets[name]['rms'] for name in names]
            self.assertEqual(levels, sorted(levels))
            self.assertGreater(levels[-1]/levels[0], 2)
        self.assertLess(max(a['peak'] for a in assets.values()), .7)

    def test_studio_seed_matches_shipped_bank_and_cues(self):
        # The browser studio starts from seed.js; it must not drift from the game files.
        text = (ROOT/'studio/seed.js').read_text().strip()
        prefix = 'window.MIA_SEED = '
        self.assertTrue(text.startswith(prefix) and text.endswith(';'))
        seed = json.loads(text[len(prefix):-1])
        self.assertEqual(seed['bank'], self.bank)
        self.assertEqual(seed['cues'], self.doc['cues'])

    def test_revision_three_customizations_migrate_without_restoring_old_emitters(self):
        from mia_cue.engine import normalize
        from mia_cue.spaces import merge_overrides
        baseline = json.loads((ROOT/'game/audio/cues_v3_defaults.json').read_text())
        custom = json.loads(json.dumps(baseline))
        custom['cues']['bell.normal']['gain'] = .23
        merged = merge_overrides(self.doc,custom,baseline,normalize)
        self.assertEqual(merged['cues']['bell.normal']['gain'],.23)
        self.assertFalse(merged['scenes']['corridor']['emitters'])
        self.assertIn('suspense.other_close_0', merged['cues'])


if __name__=='__main__':
    unittest.main()
