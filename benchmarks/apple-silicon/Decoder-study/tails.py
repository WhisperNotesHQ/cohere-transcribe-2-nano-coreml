"""Post hoc diagnostics. All three clocks include all valid observations. No model selection."""
import csv
import json
import math
import statistics
import sys
from pathlib import Path

here = Path(__file__).resolve().parent

def rows(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

def at(xs, p):
    return sorted(xs)[math.ceil(p * len(xs)) - 1]

def decode(path):
    key = json.loads((path/'revealed/key.json').read_text())
    data = {method: [[] for _ in range(8)] for method in key['raw']}
    for r in rows(path/'per-clip.csv'):
        data[key['map'][r['code']]][int(r['block'])].append(r)
    for method, folds in data.items():
        assert all(len(fold) == 28 for fold in folds)
        ids = [[r['id'] for r in fold] for fold in folds]
        assert len({i for v in ids for i in v}) == 224
        assert all(ids[i] == [q['id'] for q in data['A'][i]] for i in range(8))
        sums = [sum(float(r['latency_ms']) for r in fold) for fold in folds]
        proc = {int(r['block']): float(r['run_ms']) for r in rows(path/'process.csv')
                if key['map'][r['code']] == method}
        assert len(proc) == 8 and all(math.isclose(t,proc[i],rel_tol=1e-7) for i,t in enumerate(sums))
    return data

def section(device,path):
    data = decode(path)
    lines = ['## ' + device, '', 'Arm | All 224 calls (s) | Median (ms) | p95 | p99 | Slowest | ID | Time to first token (ms)',
             '--- | ---: | ---: | ---: | ---: | ---: | --- | ---:']
    for arm, folds in data.items():
        all_rows = [row for fold in folds for row in fold]
        times = [float(row['latency_ms']) for row in all_rows]
        slow = all_rows[times.index(max(times))]
        lines.append(f"{arm} | {sum(times)/1000:.3f} | {statistics.median(times):.1f} | "
                     f"{at(times,.95):.1f} | {at(times,.99):.1f} | {max(times):.1f} | "
                     f"{slow['id']} | {float(slow['ttft_ms']):.1f}")
    lines.extend(['', 'Arm | First longer input in each process, in block order (ms) | Other longer inputs (n) | Median for those inputs (ms)',
                  '--- | --- | ---: | ---:'])
    for arm, folds in data.items():
        # Numeric cutoff matches Window.init in Sources/Audio.swift. The peer uses its own buckets.
        large = [[float(r['ttft_ms']) for r in fold if int(r['frames'])//160 > 1501] for fold in folds]
        assert len(large) == 8 and all(large)
        rest = [t for fold in large for t in fold[1:]]
        seq = ' · '.join(f'{fold[0]:.1f}' for fold in large)
        lines.append(f'{arm} | {seq} | {len(rest)} | {statistics.median(rest):.1f}')
    return lines

def document(root):
    text = ['# First use of a longer input', '',
            'This is a diagnostic added after inspecting the first Mac results. Every valid call stays in the original timing comparison. We also sum all eight folds here. An expensive first call affects that sum even if it barely changes the median. Each fold uses a new process and different recordings. The OS can keep caches between processes.', '',
            'The first table for each device describes individual calls. Percentiles use nearest rank. The last column measures time to the first token on the slowest call. The second table examines **time to the first token** for inputs above the 1,501-frame encoder shape in Whisper Notes. The eight warm-up items never reach this shape limit. The same input filter is used for all arms, including those with different encoder shapes. Differences can reflect the audio, initialization, system load and specialization. These measurements cannot isolate those effects.', '']
    for device in ('M5','A14'):
        text.extend(section(device,root/'results'/device/'Transfer'))
        text.append('')
    return '\n'.join(text)

if __name__ == '__main__':
    if sys.argv[1:] == ['--check']:
        assert (here/'TAILS.md').read_text() == document(here)
    elif len(sys.argv)==1:
        print(document(here),end='')
    else:
        raise SystemExit('Run without arguments, or use --check')
