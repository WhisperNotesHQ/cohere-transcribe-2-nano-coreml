"""Run with python3.12 -ISB test_stages.py. No models or audio required."""
import json
import math
import runpy
import unittest
from pathlib import Path

runner = runpy.run_path(str(Path(__file__).with_name('paired.py')))

class EventLog:
    def __init__(self, events):
        self.events = events

    def read_bytes(self):
        return b'\n'.join(json.dumps(event).encode() for event in self.events)

def fixture(engine):
    sdk = engine == 'sdk'
    plan = [dict(id=key, frames=1, sha256='hash') for key in
            ['warm'] + [str(i) for i in range(33)]]
    events = [dict(event='start', runtime=runner['SDK'], revision=runner['Q8'], phase='repeat'),
              dict(event='load', decoder_variant='v5', cross_kv_loaded=True, alignment_loaded=True)]
    for i, r in enumerate(plan):
        item = dict(**r, event='item', lang='en', words=[1], timing_warning=False,
                    alignment_errors=0, text='x', tokens=3, seconds=10 if i else 1000)
        times = dict(encoder_s=1, decoder_s=5, timing_s=2)
        if sdk and i:
            events.append(dict(**times, event='window', id=r['id'], lo=0, hi=1,
                               text='x', words=[1], seconds=9))
        elif sdk:
            item['event']='warm'
        elif i:
            item.update(times)
        events.append(item)
    return EventLog(events + [dict(event='done')]), plan

class StageTests(unittest.TestCase):
    def test_primer_excluded_and_outer_clock_unchanged(self):
        for engine in ('sdk','wn'):
            log, plan = fixture(engine)
            original = runner['collect'](log, engine, plan)
            result, count = runner['collect'](log, engine, plan, stages=True)
            self.assertEqual(count, 99)
            self.assertEqual(original, 330)
            self.assertEqual(result, dict(encoder=33, decoder=165, alignment=66, other=66, total=original))

    def test_incomplete_or_invalid_clock_never_becomes_other(self):
        for engine in ('sdk','wn'):
            for value in (None, 0, -1, math.nan, math.inf, 10):
                log, plan = fixture(engine)
                span = log.events[3]
                if value is None:
                    del span['decoder_s']
                else:
                    span['decoder_s']=value
                with self.assertRaises(ValueError):
                    runner['collect'](log, engine, plan, stages=True)

    def test_paired_deltas_before_medians(self):
        rows=[]
        for wn,sdk in [(8,10), (9,20), (19,19)]:
            a = dict(encoder=2, decoder=wn-2, total=wn)
            b = dict(encoder=1, decoder=sdk-1, total=sdk)
            rows.append(dict(stages_s=dict(wn=a, sdk=b, sdk_minus_wn=runner['difference'](b,a)),
                             tokens=dict(wn=100, sdk=101)))
        stages=runner['stage_summary'](rows)
        mean=stages['mean_s']['sdk_minus_wn']
        self.assertEqual(mean['encoder'], -1)
        self.assertAlmostEqual(mean['encoder']+mean['decoder'], mean['total'])
        self.assertAlmostEqual(mean['total'], 13/3)
        self.assertEqual(stages['median_s']['sdk_minus_wn']['total'], 2)

if __name__ == '__main__':
    unittest.main()
