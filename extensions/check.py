"""Independent subset enumeration using scaled integers. Check paired lock controls."""
import sys,csv,json,math
from pathlib import Path
from collections import Counter
from summarize_checks import describe
def brute(src,sweep):
    groups={}
    for r in csv.DictReader(open(src)):
        groups.setdefault((r['site'],r['period'],r['mb']),[]).append(tuple(int(r[x]) for x in ('k','B','S','G','A')))
    count=0
    for row in csv.DictReader(open(sweep)):
        n=int(row['n']);d=int(row['span']);t=round(100*float(row['tau']));e=round(10*float(row['radius']))
        xs=sorted(groups[tuple(row[x] for x in ['site','period','mb'])])[(7-n)//2:(7+n)//2]
        # q=4 MiB/25 times 1/d or d. Ten times counts represents clipped residuals exactly.
        panels=[]
        for m in (1,d*d):
            vec=[]
            for k,B,S,G,A in xs:
                C=dict(merge=G,cap=A,split=S)[row['rule']]
                vec.append([250*d*B+4*1048576*m*v for v in (10*G,10*S,max(10*G,10*C-e*(S-G)),min(10*S,10*C+e*(S-G)))])
            panels.append(vec)
        best=[math.inf]*3
        for mask in range(1<<n):
            count+=1
            a=[2*((mask>>i)&1) for i in range(n)]
            cost=sum(1+i*int(row['price']) for i,j in enumerate(a) if j)
            feasible=set(range(n))
            for k,v in enumerate(panels):
                L=[r[j] for r,j in zip(v,a)]
                ok={i for i,j in enumerate(a) if 100*v[i][j+1]<=(100+t)*min(L[:i]+L[i+1:])}
                if ok:best[k]=min(best[k],cost)
                feasible&=ok
            if feasible:best[2]=min(best[2],cost)
        assert float(row['joint'])==best[2] and int(row['both'])==int(max(best[:2])<math.inf)
        if math.isfinite(best[2]):assert int(row['premium'])==best[2]-max(best[:2])
    print('subset checks',count)
def locks(folder):
    p=Path(folder)
    conf=(p/'conf/nginx.conf').read_text()
    assert 'location ~ ^/1/locked/ { proxy_cache_lock on;' in conf and 'proxy_cache_lock off;' in conf
    r=[json.loads(x) for x in (p/'raw.jsonl').read_text().splitlines()]
    schedule=[json.loads(x) for x in (p/'schedule.jsonl').read_text().splitlines()]
    assert len(r)==36
    for h in (1,2):
        times=[]
        for mode in ['overlap','locked']:
            g=sorted([x for x in r if x['protocol']==h and x['mode']==mode],key=lambda x:x['block'])
            assert [x['block'] for x in g]==list(range(1,10))
            for x in g:
                assert schedule[x['block']-1]['arms'][x['pos']]==[1,mode,h]
                c,w=x['phases']
                assert len(x['times'])==8 and not w['wire']
                assert {y['a'] for y in c['wire']}=={0,65536}
                assert all(('/locked/' in y['object'])==(mode=='locked') and y['b']==y['a']+65536 for y in c['wire'])
            times.append([x['phases'][0]['elapsed'] for x in g])
            print(h,mode,Counter(len(x['phases'][0]['wire']) for x in g),describe(times[-1]))
        print('paired on minus off',describe([b-a for a,b in zip(*times)]))
if __name__=='__main__':
    if len(sys.argv)==2:locks(sys.argv[1])
    else:brute(*sys.argv[1:])
