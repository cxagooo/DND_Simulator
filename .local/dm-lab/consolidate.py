import json
from pathlib import Path
from collections import Counter
base=Path(__file__).parent
td=Path('tests/dm')
def rd(path): return json.loads(path.read_text())
sets=rd(base/'key.json')
sets.update({'lemon':[1,'F'],'basil':[2,'F']})
rows={}
for r in rd(base/'main_results.json'):
    rows[r['rep'],r['id'],r['arm']]=r['judges']
allreplies={}
for key,(rep,arm) in {**sets,**rd(base/'extra_key.json')}.items():
    for id,text in rd(base/'out'/(key+'.json')).items():
        trial=(rep if key in sets else 3,id,arm)
        allreplies[trial]=dict(reply=text,ratings=rows.get(trial,[]),rank=[None,None] if id in 'DF' else [0,0])
reasons=[]
for j in (1,2):
    info=rd(base/f'panel{j}_map.json')
    result=rd(base/f'judge/panel{j}.json')
    assert set(info)==set(result)
    for k,(rep,id,arms) in info.items():
        choice=result[k]
        assert len(choice)==3 and choice[0]!=choice[1] and min(choice[:2])>=1 and max(choice[:2])<=len(arms)
        reasons.append((rep,id,j,[arms[ix-1] for ix in choice[:2]],choice[2]))
        for place,v in enumerate(choice[:2],1):
            allreplies[rep,id,arms[v-1]]['rank'][j-1]=place
print(*sorted(reasons),sep='\n')
print('replies',len(allreplies))
for condition in ['PGU','PG','PGUKRV','HLNTZ']:
    for ords in ([1],[1,2]):
        print(condition,ords,Counter(arm for (rep,id,arm),d in allreplies.items() if id in condition for place in d['rank'] if place in ords))
out=[dict(batch=rep,scene=id,variant=a,**v) for (rep,id,a),v in sorted(allreplies.items())]
(td/'responses.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in out))
