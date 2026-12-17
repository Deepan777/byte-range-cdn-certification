"""Independent corner and purchase checks, then a controlled historical sweep."""
from pathlib import Path
import sys,csv,random,itertools as it,json,math
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from certify import needed,search,regret
def risk(z,Q,box,shared=False):
    n=len(z)
    vals=[F(0)]*n
    for q in set([*Q,F(sum(Q),2)]):
        axes=[set([l,h,(l+h)/2]) for l,h in box]
        for a in ([(x,)*n for x in axes[0]] if shared else it.product(*axes)):
            c=[B+q*(S*x+G*(1-x)) for (B,S,G),x in zip(z,a)]
            if min(c)<=0:raise ValueError('positive costs required')
            vals=[max(r,F(x,min(c))-1) for r,x in zip(vals,c)]
    return vals
def audit():
    rng=random.Random(1712)
    try:risk([(0,0,0)]*2,[0],[(F(0),F(1))]*2)
    except ValueError:pass
    else:raise AssertionError()
    count=inf=ties=0
    for k in range(180):
        n=2+k%2
        z=[(rng.randint(1,12),rng.randint(2,8),rng.randint(1,2)) for _ in range(n)]
        if k%9==0:z[1]=z[0]
        Q=[0 if k%2 else 1,k%6+1] if k%5 else [0]
        t=rng.choice([F(0),F(1,10),F(1,2)])
        prior=[(F(0),F(1))]*n
        post=[rng.choice([(F(0),F(0)),(F(1),F(1)),(F(1,4),F(3,4)),prior[0]]) for _ in z]
        done={i for i in range(n) if rng.randrange(4)==0}
        w=[rng.randint(1,7) for _ in z]
        for coupled in (False,True):
            r=risk(z,Q,prior,coupled)
            assert r==regret(z,Q,*zip(*prior),not coupled)
        best=math.inf
        for sub in it.product([0,1],repeat=n):
            if any(sub[i] for i in done):continue
            b=[post[i] if on else prior[i] for i,on in enumerate(sub)]
            r=risk(z,Q,b)
            assert r==regret(z,Q,*zip(*b),True)
            count+=1
            ties+=sum(v<=t for v in r)>1
            if min(r)<=t:best=min(best,sum(a*b for a,b in zip(w,sub)))
        assert best==needed(z,Q,t,w,post,prior,done)[0]
        inf+=math.isinf(best)
    return dict(seed=1712,cases=180,subsets=count,infeasible=inf,multiple=ties)
def sweep(src,dst):
    groups={}
    for x in csv.DictReader(open(src)):
        key=(x['site'],int(x['period']),int(x['mb']))
        groups.setdefault(key,[]).append(tuple(int(x[y]) for y in ['k','B','S','G','A']))
    assert len(groups)==36
    with open(dst,'x',newline='') as f:
        out=csv.writer(f)
        out.writerow('site period mb n span tau rule radius price independent shared both joint premium path pass2 passall'.split())
        for key,rows in sorted(groups.items()):
            rows.sort()
            assert [r[0] for r in rows]==[32,64,128,256,512,1024,2048]
            for n,span,t,rule,e,price in it.product([3,5,7],[1,4,16],[0,.05,.1],['merge','cap','split'],[0,.1],[0,1]):
                r=rows[(7-n)//2:(7+n)//2]
                z=[x[1:4] for x in r]
                q=1048576*.16
                Q=sorted(set([q/span,q*span]))
                w=[1]*n if price==0 else [1+i for i in range(n)]
                a=[{'merge':0,'split':1,'cap':(c-g)/(s-g) if s!=g else 0}[rule] for _,b,s,g,c in r]
                p=[(max(0,v-e),min(1,v+e)) for v in a]
                w0=[needed(z,[x],t,w,p)[0] for x in Q]
                joint=needed(z,Q,t,w,p)[0]
                both=all(map(math.isfinite,w0))
                assert joint>=max(w0)
                rv=[min(regret(z,Q,[0]*n,[1]*n,b)) for b in [True,False]]
                assert rv[0]+1e-12>=rv[1]
                h=search(z,Q,lambda i:p[i],'active',t,n,w)
                ok=h['status']=='pass'
                if ok:assert math.isfinite(joint)
                out.writerow([*key,n,span,t,rule,e,price,*rv,int(both),joint,joint-max(w0) if math.isfinite(joint) else '',len(h['path']),int(ok and len(h['path'])<=2),int(ok)])
if __name__=='__main__':
    print(json.dumps(audit()))
    if len(sys.argv)>1:sweep(*sys.argv[1:])
