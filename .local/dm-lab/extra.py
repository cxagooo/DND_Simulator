from pathlib import Path
import json
base=Path(__file__).parent
def rd(path): return json.loads(path.read_text())
var=base/'variant'
cases=rd(base/'extra_cases.json')
attrs=rd(base/'extra_config.json')
old=(var/'original.md').read_text()
new=(var/'new.md').read_text()
phases=rd(var/'phases.json')
tips=rd(var/'tips.json')
names={'cobalt':[1,'A'],'pearl':[1,'D'],'topaz':[1,'E']}
for label,(_,a) in names.items():
    s=(old if a=='A' else new)+'\n---\n\n# 本次分立片段\n'
    for c in cases:
        id=c['id']
        stage,info=attrs[id]
        s+=f"\n## {id}\n{c['scene']}\n{c['event']}\n"
        if a=='E': s+='当事人此刻　'+info+'\n'
        if a in 'DE' and stage in tips:
            s+='当场主持提示　'+(tips if a=='D' else phases)[stage]+'\n'
    (base/'input'/f'{label}.md').write_text(s)
(base/'extra_key.json').write_text(json.dumps(names))
