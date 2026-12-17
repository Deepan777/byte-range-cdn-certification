"""Usage: python extensions/summarize_checks.py sweep.csv run_directory new_summary.json"""
import csv,math,json,sys
from pathlib import Path
from statistics import median,quantiles
from collections import Counter
def describe(y):
    assert len(y)==9
    s=sorted(y)
    q=quantiles(s,method='inclusive')
    return [round(a,4) for a in [q[1],q[0],q[2],s[1],s[-2]]]
def native(folder):
    p=Path(folder)
    runs=[json.loads(l) for l in (p/'raw.jsonl').read_text().splitlines()]
    sched=[json.loads(l) for l in (p/'schedule.jsonl').read_text().splitlines()]
    assert len(runs)==162 and len(sched)==9
    seen=set()
    for r in runs:
        h,m,b=r['protocol'],r['mode'],r['block']
        assert sched[b-1]['arms'][r['pos']]==[r['p'],m,h]
        seen.add((r['p'],m,h,b))
        assert len(r['times'])==8
        target=2 if m=='overlap' else 8
        for j,ph in enumerate(r['phases']):
            wire=ph['wire']
            for w in wire:
                a=w['a']//65536
                assert w['b']-w['a']==65536 and (m=='overlap' or a//2==int(w['seq'].split('-')[1]))
            if not j:
                assert {w['a']//65536 for w in wire}==set(range(target))
                r['N']=len(wire)
                r['bad']=int(r['N']!=target)
                r['up']=len(set(w['conn'] for w in wire))
            r['warm' if j else 'cold']=ph['elapsed']
            if j:r['warmN']=len(wire)
    assert len(seen)==162
    res={}
    for i in range(3):
        for m in ('serial','distinct','overlap'):
            group={}
            for h in (1,2):
                xs=sorted([r for r in runs if r['p']==i and r['mode']==m and r['protocol']==h],key=lambda r:r['block'])
                group[h]=xs
                res[f'{i}-{m}-{h}']={**{k:dict(Counter(r[k] for r in xs)) for k in ['N','warmN','connections','up']},**{k:describe([r[k] for r in xs]) for k in ['cold','warm']},'bad':sum(r['bad'] for r in xs)}
            res[f'{i}-{m}-delta']=describe([b['cold']-a['cold'] for a,b in zip(group[1],group[2])])
    return res
def sensitivity(file):
    rows=list(csv.DictReader(open(file)))
    assert len(rows)==11664
    def panel(**kwargs):
        g=[x for x in rows if all(float(x[k])==v for k,v in kwargs.items())]
        return [len(g),sum(float(x['shared'])<=float(x['tau'])+1e-12 for x in g),sum(float(x['independent'])<=float(x['tau'])+1e-12 for x in g),sum(int(x['both']) for x in g),sum(math.isfinite(float(x['joint'])) for x in g),sum(float(x['premium'] or 0)>0 for x in g),sum(int(x['pass2']) for x in g),sum(int(x['passall']) for x in g)]
    base=dict(n=7,tau=.05,radius=0)
    out={'all':panel(),'unit':panel(price=0)}
    for k,vs in [('span',[1,4,16]),('tau',[0,.05,.1]),('radius',[.1]),('n',[3,5]),('mb',[64,256,1024])]:
        for v in vs:out[k+str(v)]=panel(price=0,**{**base,k:v})
    for w in [0,1]:
        v=[int(x['joint']) for x in rows if int(x['price'])==w and math.isfinite(float(x['joint']))]
        out['finite_cost'+str(w)]=[len(v),sum(v),median(v)]
    return out
if __name__=='__main__':
    json.dump(dict(sensitivity=sensitivity(sys.argv[1]),native=native(sys.argv[2])),open(sys.argv[3],'x'),indent=2)
