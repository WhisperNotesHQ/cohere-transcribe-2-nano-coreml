"""Build a table for independent edit-distance checks from local text. No raw phrases in the export."""
from pathlib import Path
import sys, json, hashlib, csv
def text_sha(value):return hashlib.sha256(value.encode()).hexdigest()
def score(items,reference,outputs,order,normalizer):
    data,encodings=[],[]
    for row in items:
        ident=row['id']
        lang,text=reference[ident]
        assert lang==row['lang']
        units=normalizer.units(text,lang)
        metric='CER'if lang in ('zh','ja','ko')else'WER'
        join='' if metric=='CER'else' '
        ref=text_sha(join.join(units))
        assert ref==row['ref'] and units
        vocab={}
        def integerize(seq):return [vocab.setdefault(x,len(vocab)) for x in seq]
        codes=dict(id=ident,lang=lang,reference=integerize(units))
        for arm in order:
            x=outputs[arm,ident]
            assert x['id']==ident and x['lang']==lang and x['sha']==row['sha256']
            hypothesis=x['transcript_local']
            assert text_sha(hypothesis)==x['text']
            words=normalizer.units(hypothesis,lang)
            codes[arm]=integerize(words)
            data.append(dict(device='M5',group='holdout224',arm=arm,id=ident,lang=lang,pcm=x['sha'],frames=x['frames'],
                normalized_sha256=ref,text_sha256=x['text'],hyp_sha256=text_sha(join.join(words)),
                metric=metric,ref_units=len(units),hyp_units=len(words),edits=normalizer.distance(units,words),
                timed_labels=x['words'],labels_sha256=x['labels'],times_sha256=x['times'],empty=int(x['empty']),
                missing=int(x['missing']),warning=int(x['flag']),bounds_warning=int(not x['valid']),order_warning=int(not x['ordered'])))
        encodings.append(codes)
    return data,encodings
def write(path,rows):
    with path.open('x',encoding='utf-8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
