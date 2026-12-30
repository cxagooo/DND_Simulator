import json, random,sys
from pathlib import Path
base=Path(__file__).parent
n=sys.argv[1]
def rd(p): return json.loads(p.read_text())
if n=='main':
    names=rd(base/'key.json')
    cases=rd(Path('tests/dm/scenes.json'))
else:
    names=rd(base/(n+'_key.json'))
    cases=rd(base/(n+'_cases.json'))
data={label:rd(base/'out'/(label+'.json')) for label in names}
for k,v in data.items():
    assert set(v)==set(x['id'] for x in cases) and all(type(s)==str and s.strip() for s in v.values()),(k,v.keys())
print('Coverage',len(cases),len(names))
for j in [1,2]:
    key={}
    rng=random.Random(752+j)
    cnt=0
    ss=(base/'rubric.md').read_text()
    rows=list(cases)
    rng.shuffle(rows)
    for c in rows:
        id=c['id']
        ss+=f"\n## 场景 {id}\n{c['scene']}\n{c['event']}\n"
        labels=list(names)
        rng.shuffle(labels)
        for label in labels:
            cnt+=1
            key[str(cnt)]=[label,id]
            ss+=f"\n【{cnt}】 {data[label][id]}\n"
    (base/f'judge/{n}{j}.md').write_text(ss)
    (base/f'{n}map{j}.json').write_text(json.dumps(key))
