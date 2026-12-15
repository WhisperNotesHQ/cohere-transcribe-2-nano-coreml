"""Build tables from the parent comparison, including controls with no demonstrated saving."""
import csv,sys
from pathlib import Path
def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

def document(root):
    lines=['# Holding the INT8 recognizer fixed', '',
           'A uses the public Whisper Notes weights. B uses the original typealias INT8 weights and native Swift host. R, S, E, L, F, P, Y, G and T use the **same INT8 recognition weights as B**. The CTC projection and boundary work can differ. Numbers in one row always come from the same eight paired blocks. CPU and memory are process metrics. [Intervention definitions](PLAN-01.md) give the full schedule. [Two-factor contrasts](measurements/interactions.csv) show how effects depend on other changes.', '',
           'Time saved is the median of eight paired percentage changes. Positive values favor the second implementation. A timing pass needs seven wins or more, at least 3% paired median saving and a positive median in both launch orders. It does not certify accuracy or suitability for an app. Direction can differ by task and device. See [speech quality and timing](quality/README.md) and [missing phone runs](long/MOBILE.md).', '']
    for long in (False,True):
        folder='long' if long else 'measurements'
        rows=read(root/folder/'contrasts.csv')
        clock='wall_ms' if long else 'warm_8_ms'
        title='33 windows of English read speech, 902.945 seconds' if long else 'Eight complete clips, 80.22 seconds'
        lines.extend(['## '+title,''])
        if not long:
            lines.extend(['R reads padded FP16 rows in bulk. S uses sparse CTC. E adds an embedding lookup at runtime, L defers loading and F combines those changes. P adds faster key and value copies to F. Y vectorizes confidence processing on top of F. T includes both. G uses the dense timing head in place of sparse CTC. Comparing R with S or G with T includes the change in projection precision.', ''])
        else:
            lines.extend(['These clocks sum the individual inference calls after a warm-up pass. The later decoder study times a batch from input delivery through output collection and uses a different schedule. Compare implementations within each table. The windows stay fixed. This is a file workload, without capture or speaker assignment.', ''])
        records={(r['device'],r.get('study','Long'),r['reference'],r['arm'],r['metric']):r for r in rows}
        assert len(records)==len(rows)
        for side,label in [('M5','MacBook Air with M5'),('A14','iPhone 12 mini')]:
            lines.extend(['### '+label,'',
                'Study | Pair | Wall (s) | Time saved | Wins | Reference first | Candidate first | Peak (MiB) | Timing pass',
                '--- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---:'])
            for (dev,study,a,b,metric),r in records.items():
                if dev!=side or metric!=clock:continue
                mem=records[dev,study,a,b,'peak_MiB']
                assert int(r['n'])==8
                time=f"{float(r['baseline'])/1000:.3f} → {float(r['candidate'])/1000:.3f}"
                ram=f"{float(mem['baseline']):.1f} → {float(mem['candidate']):.1f}"
                saved,first,second=(f"{float(r[k]):+.2f}%" for k in ('relative_saving_pct','baseline_first_pct','candidate_first_pct'))
                lines.append(' | '.join((study,a+' → '+b,time,saved,r['wins']+'/8',first,second,ram,'Yes' if int(r['direction'])else 'No')))
            lines.append('')
        lines.extend([f'[All clocks and order splits]({folder}/contrasts.csv) · [Individual processes]({folder}/process.csv) · [Phone trial ledger]({folder}/phone-attempts.csv)',''])
    return '\n'.join(lines)
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    if sys.argv[1:]==['--check']:assert document(root)==(root/'TABLES.md').read_text()
    elif len(sys.argv)==1:print(document(root),end='')
    else:raise SystemExit('Run without arguments, or use --check')
