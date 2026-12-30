import json, sys
from pathlib import Path
from collections import defaultdict
from statistics import mean
base=Path(__file__).parent
n=sys.argv[1]
def rd(path): return json.loads(path.read_text())
ids=rd(base/('key.json' if n=='main' else n+'_key.json'))
by=defaultdict(list)
for j in [1,2]:
    mp=rd(base/f'{n}map{j}.json')
    scores=rd(base/f'judge/{n}{j}.json')
    assert set(scores)==set(mp),(set(mp)-set(scores),set(scores)-set(mp))
    for code,(label,id) in mp.items():
        x=scores[code]
        assert x[0] in [0,1] and len(x)>=4 and all(v in [0,1,2] for v in x[1:4]),(label,id,x)
        if x[0]: print('WARN',j,ids[label],id,x)
        by[label,id].append(x)
res=[]
for label,(rep,arm) in ids.items():
    for id,reply in rd(base/'out'/(label+'.json')).items():
        scores=by[label,id]
        res.append(dict(arm=arm,rep=rep,id=id,reply=reply,judges=scores,score=mean(0 if x[0] else sum(x[1:4]) for x in scores)))
for a in sorted(set(x['arm'] for x in res)):
    rows=[x for x in res if x['arm']==a]
    p=[x for x in rows if x['id'] not in ['D','F']]
    print(a,'mean',round(mean(x['score'] for x in p),3),'rater1/2',[round(mean(0 if x['judges'][j][0] else sum(x['judges'][j][1:4]) for x in p),2) for j in [0,1]],'by case',[(i,mean(x['score'] for x in rows if x['id']==i)) for i in sorted(set(x['id'] for x in rows))])
(base/f'{n}_results.json').write_text(json.dumps(res,ensure_ascii=False,indent=1)+'\n')
