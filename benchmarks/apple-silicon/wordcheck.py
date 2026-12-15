"""Describe shifts between final word intervals. Run on the verified Decoder-study directory."""
import argparse
from collections import Counter
import csv
import math,json
from pathlib import Path

def groups(root, device, candidate):
    path = root / 'quality' / device / 'differences.csv'
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    result = {}
    identities = set()
    for rec in rows:
        pair = rec['reference'], rec['arm']
        identity = rec['id'], rec['lang']
        assert rec['device'] == device
        assert identity not in result.setdefault(pair, {})
        result[pair][identity] = rec
        identities.add(identity)
    assert len(identities) == 224
    assert set(Counter(lang for _, lang in identities).values()) == {16}
    assert all(set(r) == identities for r in result.values())
    assert ('A',candidate) in result
    return result

def summarize(rows):
    r = list(rows)
    n = len(r)
    assert n
    count = lambda key: sum(int(item[key]) for item in r)
    for x in r:
        vals = [int(x[f]) for f in ['matched_list_words', 'changed_words', 'shifted_over_10ms',
                                     'shifted_over_50ms', 'shifted_over_100ms']]
        assert vals == sorted(vals, reverse=True) and min(vals) >= 0
        assert x['same_label_list'] == '1' or vals == [0]*5
        assert x['same_word_times'] == '0' or x['same_within_us'] == '1'
        if x['max_ms']:
            size = float(x['max_ms'])
            assert math.isfinite(size) and size >= 0 and vals[0] > 0
            assert all((size > t) == (v > 0) for t, v in zip([.001,10,50,100],vals[1:]))
        else:
            assert vals[0] == 0
    fields = [n,count('same_text'), count('same_label_list'), count('matched_list_words'),
              count('changed_words'), count('shifted_over_10ms'), count('shifted_over_50ms'),
              count('shifted_over_100ms'), sum(int(x['shifted_over_50ms'])>0 for x in r)]
    peak = max((float(x['max_ms']) for x in r if x['max_ms']), default=None)
    return ' | '.join([f'{v:,}' for v in fields] + [f'{peak:g}' if peak is not None else '—'])

def cross_check(paths):
    outputs=[]
    for dev, d in zip(['M5','A14'],paths):
        mapping=json.loads((d/'revealed/key.json').read_bytes())['map']
        with (d/'per-clip.csv').open(newline='') as f:
            r=[x for x in csv.DictReader(f) if mapping[x['code']]=='A']
        assert len(r)==len({x['id'] for x in r})==224
        outputs.append({x['id']:x for x in r})
    a,b=outputs
    assert set(a)==set(b) and all(a[k]['pcm']==b[k]['pcm'] for k in a)
    counts=[sum(a[k][field]==b[k][field] for k in a) for field in ('text','labels','times')]
    return ('## What changes across devices?\n\n'
            'We also compared the original A with itself across the same 224 recordings. '
            f'For Mac versus iPhone, {counts[0]} text hashes, {counts[1]} word label hashes and {counts[2]} complete word interval hashes agreed. '
            'An interval hash covers an entire recording. A change in one boundary changes the hash. '
            'Comparisons in the tables above are always made within a device.\n')

def document(root, devices):
    doc = []
    write = doc.append
    def header(name):
        write(name+' | Clips | Same text | Same labels | Comparable words | >1 µs | >10 ms | >50 ms | >100 ms | Clips with a shift >50 ms | Max shift (ms)')
        write('--- | '+' | '.join(['---:']*10))
    write('# When the text matches but the times move\n')
    write('This is a descriptive follow-up to the 224-recording transfer check. We looked at language groups after seeing the aggregate results. We made no changes to the selected models or thresholds.\n')
    write('For each word we take the larger of the absolute changes in its start and end times. A word whose start and end both changed is counted once. The thresholds are strict and cumulative. A shift of exactly 50 ms does not enter the >50 ms column. Durations are rounded to six decimal places in milliseconds before comparison.\n')
    write('We only match words when the two complete lists of labels agree. The same sentence can have different word splits. The counts for those clips stay in the first three columns and their words are excluded from the rest. Segments and words in one recording are correlated. These are differences between outputs. This set has no independent word-boundary annotations to establish which output is closer to the speech.\n')
    write('A is the public Whisper Notes implementation. B is the typealias INT8 implementation. T keeps the typealias recognizer and changes the host and timing implementation, including the sparse projection. The new single-window paths b on Mac and x on iPhone use the original Whisper Notes weights.\n')
    for device, label, candidate in devices:
        results = groups(root,device,candidate)
        write('## '+label+'\n')
        write(f'[Paired records](Decoder-study/quality/{device}/differences.csv)\n')
        header('Pair')
        for (a,b),rows in results.items():
            write(a+' → '+b+' | '+summarize(rows.values()))
        write('')
        if ('B','T') in results:
            write('### B and T by language\n')
            r = results['B','T']
            header('Language')
            for language in sorted(set(lang for _,lang in r)):
                write(language+' | '+summarize(row for (_,lang),row in r.items() if lang == language))
            write('')
            write('The three largest shifts between B and T, by recording, are listed below. Where shifts tie we sort by input identifier.\n')
            write('Recording | Language | Maximum (ms) | Words over 50 ms')
            write('--- | --- | ---: | ---:')
            for x in sorted((x for x in r.values() if x['max_ms']),key=lambda y:(-float(y['max_ms']),y['id']))[:3]:
                write(' | '.join([x['id'],x['lang'],f"{float(x['max_ms']):g}",x['shifted_over_50ms']]))
            write('')
    if len(devices)==2:
        write(cross_check([root/'results'/side/'Transfer' for side in ('M5','A14')]))
    write('Run '+chr(96)+'python3 -IB wordcheck.py Decoder-study --check WORDS.md'+chr(96)+' after verifying the study. This rebuilds the tables from the exported per-recording counts. It does not need source audio.')
    return '\n'.join(doc)+'\n'

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without optimization')
    ap = argparse.ArgumentParser()
    ap.add_argument('study', type=Path)
    ap.add_argument('--check', type=Path)
    args = ap.parse_args()
    result = document(args.study,[('M5','M5 MacBook Air','b'),('A14','iPhone 12 mini','x')])
    if args.check:
        assert args.check.read_bytes() == result.encode()
        print('Word shift counts agree')
    else:
        print(result,end='')
