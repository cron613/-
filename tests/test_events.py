import copy
import json
from pathlib import Path
import unittest
from test_engine import Backend, Clock
from mia_cue.engine import CueEngine, CueError
from mia_cue.events import EventRack, PerceptionDirector, curve, validate_bank


class EventTests(unittest.TestCase):
    def setUp(self):
        self.clock=Clock();self.backend=Backend();self.e=CueEngine(self.backend,self.clock)
        self.e.register('s',files=['s.ogg'],bus='foley',loop=True,max_instances=8)
        self.e.register('a',files=['a.ogg'],bus='sfx',max_instances=8)
        self.bank={'schema':1,'kind':'mia_event_bank','parameters':{
          'Tension':dict(min=0,max=1,default=0,smooth=.4,scope='global'),
          'Distance':dict(min=0,max=25,default=10,smooth=.5,scope='global'),
          'Occlusion':dict(min=0,max=1,default=0,smooth=.2,scope='global'),
          'Uncertainty':dict(min=0,max=1,default=0,smooth=.2,scope='global'),
          'Memory':dict(min=0,max=1,default=0,smooth=.2,scope='global'),
          'Local':dict(min=0,max=1,default=.1,smooth=0,scope='local'),
          'Timeline':dict(min=0,max=600,default=0,smooth=0,scope='local')},
          'events':{'test':dict(duration=4,loop=True,max_instances=2,release=.3,clips=[dict(id='layer',cue='s',at=0,duration=4,gain=.8,loop=True,attack=.2,release=.2,automation={'gain':dict(parameter='Tension',points=[[0,.1],[1,1]])}),dict(id='spot',cue='a',at=1,duration=.5,gain=.5)])},
          'snapshots':{'focus':dict(attack=.2,release=.4,buses={'music':.2})}}
        self.r=EventRack(self.e);self.r.load(self.bank)
    def advance(self,n):self.clock.advance(n);self.e.tick();self.r.tick()

    def test_curve_interpolation_and_parameter_smoothing(self):
        self.assertEqual(curve([[0,0],[1,1]],.25),.25)
        self.r.parameter('Tension',1);self.advance(.2)
        self.assertGreater(self.r.parameters['Tension'],0);self.assertLess(self.r.parameters['Tension'],1)
        with self.assertRaises(CueError):self.r.parameter('Tension',2)
    def test_local_parameters_are_independent(self):
        a=self.r.start('test');b=self.r.start('test');self.r.parameter('Local',.8,instance=a,immediate=True)
        self.assertEqual(self.r.instances[a]['local']['Local'],.8)
        self.assertEqual(self.r.instances[b]['local']['Local'],.1)
    def test_snapshot_reference_owners_restore_original_mixer(self):
        self.bank['events']['test']['snapshots']=['focus'];self.r.load(self.bank)
        self.e.set_bus('music',gain=.7);a=self.r.start('test');b=self.r.start('test');self.advance(.2)
        self.assertAlmostEqual(self.e._bus_gain('music'),.8*.7*.2)
        self.r.stop(a,immediate=True);self.assertIn(b,self.r.snapshots['focus']['owners'])
        self.r.stop(b,immediate=True);self.advance(.5)
        self.assertAlmostEqual(self.e._bus_gain('music'),.8*.7)
    def test_stop_cancels_future_clips_and_preserves_release_state(self):
        a=self.r.start('test');self.r.stop(a);self.advance(.15)
        self.assertEqual(self.r.instances[a]['state'],'releasing')
        self.advance(2);self.assertNotIn(a,self.r.instances)
        self.assertFalse([x for x in self.e.history if x['cue']=='a' and x['kind']=='play'])
    def test_global_panic_prevents_restarting_on_later_tick(self):
        self.r.start('test');self.e.stop_all();self.advance(20)
        self.assertFalse(self.r.instances);self.assertFalse(self.e.active)
    def test_silence_cleans_event_instances_and_snapshots(self):
        self.r.start('test');self.r.snapshot('focus');self.e.silence(0);self.advance(1)
        self.assertFalse(self.r.instances);self.assertFalse(self.r.snapshots)
    def test_instance_limit_steals_oldest_only(self):
        a=self.r.start('test');b=self.r.start('test');c=self.r.start('test')
        self.assertNotIn(a,self.r.instances);self.assertIn(b,self.r.instances);self.assertIn(c,self.r.instances)
    def test_pause_freezes_event_timeline(self):
        a=self.r.start('test');self.e.pause_all();self.advance(10)
        self.assertEqual(self.r.instances[a]['position'],0)
        self.e.resume_all();self.advance(.25);self.assertAlmostEqual(self.r.instances[a]['position'],.25)
    def test_one_shot_does_not_loop(self):
        self.bank['events']['test']['loop']=False;self.r.load(self.bank);a=self.r.start('test');self.advance(4.2);self.advance(.4)
        self.assertNotIn(a,self.r.instances)
    def test_probability_zero_logs_omission(self):
        self.bank['events']['test']['clips'][1]['probability']=0;self.r.load(self.bank)
        self.r.start('test',seed=4);self.advance(1.1)
        self.assertTrue(any(x['kind']=='omission' for x in self.e.history))
        self.assertFalse(any(x['cue']=='a' and x['kind']=='play' for x in self.e.history))
    def test_jitter_is_bounded_and_seed_reproducible(self):
        self.bank['events']['test']['clips'][1]['jitter']=.2;self.r.load(self.bank)
        a=self.r.start('test',seed=1707);at=self.r.instances[a]['schedule']['spot'];self.r.stop(a,immediate=True)
        b=self.r.start('test',seed=1707)
        self.assertEqual(at,self.r.instances[b]['schedule']['spot']);self.assertTrue(.8<=at<=1.2)
    def test_invalid_bank_is_atomic(self):
        a=self.r.start('test');old=self.r.document();bad=copy.deepcopy(self.bank);bad['events']['test']['clips'][0]['at']=100
        with self.assertRaises(CueError):self.r.load(bad)
        self.assertEqual(self.r.document(),old);self.assertIn(a,self.r.instances)
    def test_bad_automation_and_nan_rejected(self):
        for extra in ({'gain':float('nan')},{'probability':2},{'automation':{'gain':{'parameter':'Missing','points':[[0,0],[1,1]]}}}):
            bad=copy.deepcopy(self.bank);bad['events']['test']['clips'][0].update(extra)
            with self.assertRaises(CueError):validate_bank(bad,self.e.cues)
    def test_invalid_start_parameters_leave_no_instance(self):
        with self.assertRaises(CueError):self.r.start('test',parameters={'Tension':9})
        self.assertFalse(self.r.instances)
    def test_muting_instance_bus_prevents_future_retrigger(self):
        a=self.r.start('test');self.r.mute_bus(a,'sfx');self.advance(1.1)
        self.assertFalse([x for x in self.e.history if x['cue']=='a' and x['kind']=='play'])
    def test_bank_mixer_preserves_user_bus_gain(self):
        self.bank['mixer']={'bus_gains':{'foley':.3}}
        self.e.set_bus('foley',gain=.6);self.r.load(self.bank)
        self.assertAlmostEqual(self.e._bus_gain('foley'),.8*.6*.3)
        self.e.stop_all();self.assertAlmostEqual(self.e._bus_gain('foley'),.8*.6*.3)

    def test_custom_bank_without_default_events_does_not_break_scene_direction(self):
        director=PerceptionDirector(self.r)
        director.on_scene('eden')
        self.assertIsNone(director.overlay)
        self.assertGreater(self.r.targets['Tension'],.5)

    def test_shipped_bank_validates_and_contains_missing_13th_beat(self):
        root=Path(__file__).resolve().parents[1];from mia_cue.engine import normalize
        cues=json.loads((root/'game/audio/cues.json').read_text())['cues'];cues={k:normalize(k,v) for k,v in cues.items()}
        doc=json.loads((root/'game/audio/events.json').read_text());validate_bank(doc,cues)
        ticks=doc['events']['perception.omission']['clips'];self.assertEqual(len(ticks),12)
        self.assertFalse(any(c['at']==12 for c in ticks))


if __name__=='__main__':unittest.main()
