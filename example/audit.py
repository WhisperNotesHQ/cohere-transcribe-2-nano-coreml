# Copyright 2026 Whisper Notes
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Independent result ingestion and clocks. All inputs are offline and already decoded."""
import json,math,re,statistics as st,unicodedata as ud
from collections import defaultdict
from inputs import need,read,sha,csvwrite,requests,ENG,P
def normalized(t):
    s=ud.normalize('NFKC',t).casefold()
    chars=[]
    for i,c in enumerate(s):
        if c in "'’ʼ＇":c="'" if i and i+1<len(s) and s[i-1].isalpha() and s[i+1].isalpha() else ' '
        elif ud.category(c)[0] in 'PS':c=' '
        chars.append(c)
    return ''.join(chars).split()
def dist(a,b):
    col=list(range(len(a)+1))
    for j,y in enumerate(b,1):
        prior=col;col=[j]
        for i,x in enumerate(a,1):col.append(min(prior[i]+1,col[-1]+1,prior[i-1]+(x!=y)))
    return col[-1]
def removed(a,b):
    return len(a)-next((k for k,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
def p95(v):
    return sorted(v)[math.ceil(len(v)*.95)-1] if v else None
def timing_issues(x,w,words,duration,text):
    problems=[]
    for k in ['issues','capped','capped_windows','cap','unaligned','alignment_error','align_errors','timing_warning','unreadable_windows','loop_windows','split_windows']:
        if x.get(k) or w.get(k):problems.append(k)
    if x.get('alignment')in ('unaligned','ctc_only'):problems.append('timing_fallback')
    if text.strip() and not words:problems.append('no_words')
    if any(not (0<=q['start']<=q['end']<=duration+.011) for q in words):problems.append('word_bounds')
    if any(a['start']>b['start']+.00001 for a,b in zip(words,words[1:])):problems.append('word_order')
    return problems

def inspect(folder,job):
    stage,round_no,pos,key,code=job;root=folder.parent.parent
    plan=read(folder/'plan.json')
    expected=requests(root,code,round_no)
    need(plan['rows']==expected and plan['engine']==key and plan['code']==code,'plan mismatch')
    events=[json.loads(line)for line in (folder/'result.jsonl').read_bytes().splitlines()]
    need(events[0]['event']=='start' and events[-1]['event']=='done' and events[-1].get('success',True),'incomplete')
    select=lambda n:[r for r in events if r['event']==n]
    load,=select('load');load_s=load['seconds']
    need(math.isfinite(load_s)and load_s>0,'invalid load')
    torch='-'in key
    rows=[r for r in events if r['event'] in ('warm','item','prefix')]
    need(len(rows)==len(expected),'missing requests')
    legacy=not torch and key!='wn'
    if legacy:
        need(rows[0]['event']=='warm' and rows[0]['id'] in ('en-c11','warm'),'warm alias')
        need(len(select('clip'))==len(select('window'))==len(expected)-1,'window count')
    if torch:
        need(events[0]['mode']==key and events[0]['manifest_sha256']==sha(folder/'plan.json') and
             events[0]['transcript_mode']=='verbatim' and events[0]['alignment']=='both','torch mode')
    refs=read(root/'references.json')
    tag=dict(stage=stage,round=round_no,position=pos,engine=key,first_mode=code)
    steps=[];by_clip=defaultdict(list)
    for j,(spec,x)in enumerate(zip(expected,rows)):
        i=spec['source_index'];ident=spec['id'];dur=spec['dur'];lang=spec['lang']
        need((legacy and not j)or x['id']==ident,'order')
        need(sha(spec['file'])==spec['sha256'] and abs(dur-x.get('audio_s',dur))<.000001,'audio mismatch')
        w=x;clip=x
        if legacy and j:
            clip=select('clip')[j-1];w=select('window')[j-1]
            need(clip['id']==w['id']==ident and w['lo']==0 and w['hi']==spec['frames'] and w['text']==x['text'],'window mismatch')
        for obj in [x,clip]:
            need(obj.get('lang',lang)==lang and obj.get('sha256',spec['sha256'])==spec['sha256'],'prompt/audio')
            if 'prompt'in obj:
                need(obj['prompt']==[13764,7,4,5,221,dict(en=62,zh=50,ja=98,vi=194,ko=110)[lang]],'prompt ids')
        sec=x['seconds'];text=x['text'];words=w['words']
        need(isinstance(text,str)and isinstance(words,list) and math.isfinite(sec)and sec>0,'invalid output')
        if 'word_count'in x:need(len(words)==x['word_count'],'word count')
        role='warm' if i<0 else 'direct' if '-direct-'in ident else 'final' if ident.endswith('-final') else 'prefix'
        issues=timing_issues(x,w,words,dur,text)
        if not text.strip() and role!='prefix':issues.append('empty_complete')
        chars=''.join(normalized(text))
        # Strip Symphonics sentence assembly and single-window wrapper work for the
        # secondary phone comparison. Keep original item.seconds for the M5 tables.
        inner=w.get('transcriber_s',w.get('seconds',sec))
        rec=dict(**tag,step=j,id=ident,source=refs[i]['id']if i>=0 else ('en_us/0003' if code=='M' else 'en-c11'),role=role,lang=lang,audio_s=dur,
                 seconds=sec,core_transcriber_s=inner,words=len(words),empty=int(not text.strip()),
                 phone_word_bounds_issue=int(any(z['end']<=z['start']or z['start']<0 or z['end']>dur+.011 for z in words)
                   or any(a['end']>b['start']+.00001 for a,b in zip(words,words[1:]))),
                 normalized_chars=len(chars),issues='|'.join(issues),input_sha256=spec['sha256'],
                 text_sha256=__import__('hashlib').sha256(text.encode()).hexdigest())
        steps.append(rec)
        if i>=0:by_clip[i].append((rec,text))
    clips=[]
    for i,seq in by_clip.items():
        direct,=[(r,t)for r,t in seq if r['role']=='direct']
        final,=[(r,t)for r,t in seq if r['role']=='final']
        previews=[(r,t)for r,t in seq if r['role']=='prefix']
        need(direct[0]['input_sha256']==final[0]['input_sha256'] and previews,'unpaired')
        need(previews[-1][0]['step']+1==final[0]['step'],'detached final')
        audio=final[0]['audio_s'];clock=0.;first=None;first_raw=None;old='';retracted=0
        for r,t in previews:
            at=r['audio_s'];clock=max(clock,at)+r['seconds']
            chars=''.join(normalized(t))
            r.update(ready_s=clock,queue_s=max(0.,clock-at-r['seconds']),visible_lag_s=clock-at,withdrawn_chars=removed(old,chars))
            retracted+=r['withdrawn_chars'];old=chars
            if first is None and chars:first=clock
            if first_raw is None and t.strip():first_raw=clock
        over=max(0.,clock-audio);lag=over+final[0]['seconds']
        lang=refs[i]['lang']
        def units(t):
            ws=normalized(t)
            return list(''.join(ws))if lang in ('zh','ja','ko')else ws
        target=units(refs[i]['reference'])
        clips.append(dict(**tag,id=refs[i]['id'],lang=lang,metric='CER'if lang in ('zh','ja','ko') else 'WER',
             audio_s=audio,direct_first=int(seq[0][0]['role']=='direct'),direct_s=direct[0]['seconds'],final_s=final[0]['seconds'],
             direct_core_s=direct[0]['core_transcriber_s'],preview_core_s=sum(r['core_transcriber_s']for r,_ in previews),
             final_core_s=final[0]['core_transcriber_s'],
             direct_final_diff=int(direct[1]!=final[1]),first_raw_s=first_raw,first_nonempty_s=first,
             prefix_n=len(previews),preview_s=sum(r['seconds']for r,_ in previews),tick_p95_s=p95([r['seconds']for r,_ in previews]),
             tick_visible_p95_s=p95([r['visible_lag_s']for r,_ in previews]),last_gap_s=audio-previews[-1][0]['audio_s'],
             overhang_s=over,stop_wait_s=lag,ready_at_s=audio+lag,withdrawn_chars=retracted,
             final_withdrawn_chars=removed(old,''.join(normalized(final[1]))),units=len(target),
             direct_edits=dist(target,units(direct[1])),final_edits=dist(target,units(final[1])),
             last_edits=dist(target,units(previews[-1][1])),issues=sum(bool(r['issues'])for r,_ in seq)))
    c=clips[0]
    done=events[-1]
    metrics=done.get('all_metrics',done.get('metrics',{}))
    summary=dict(**tag,load_s=load_s,first_call_s=rows[0]['seconds'],load_first_call_s=load_s+rows[0]['seconds'],
                 first_empty=int(not rows[0]['text'].strip()),imports_s=done.get('imports_s'),device_s=done.get('device_s'),
                 framework_load_first_s=done.get('framework_load_first_s'),peak_MiB=metrics.get('peak_MiB'),
                 direct_s=sum(v['direct_s']for v in clips),preview_s=sum(v['preview_s']for v in clips),
                 final_s=sum(v['final_s']for v in clips),prefixes=sum(v['prefix_n']for v in clips),
                 shared_live_compute_s=sum(v['preview_s']+v['final_s']for v in clips),
                 issues=sum(bool(r['issues'])for r in steps),empty_prefixes=sum(r['empty']for r in steps if r['role']=='prefix'),
                 direct_final_diff=sum(v['direct_final_diff']for v in clips),direct_edits=sum(v['direct_edits']for v in clips),
                 final_edits=sum(v['final_edits']for v in clips),units=sum(v['units']for v in clips))
    for field in ('direct_core_s','preview_core_s','final_core_s'):
        summary[field]=sum(v[field]for v in clips)
    if code in ('D','S'):
        summary.update(first_visible_s=c['first_nonempty_s'],stop_wait_s=c['stop_wait_s'],
          first_complete_compute_s=load_s+(c['direct_s'] if code=='D' else c['preview_s']+c['final_s']),
          first_complete_sim_s=load_s+(c['audio_s']+c['direct_s'] if code=='D'else c['ready_at_s']))
        for j,(r,t)in enumerate(previews,1):summary['p'+str(j)+'_s']=r['seconds']
    return summary,clips,steps
