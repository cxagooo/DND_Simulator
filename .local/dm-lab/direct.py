from pathlib import Path
import json
base=Path(__file__).parent
var=base/'variant'
new=(var/'new.md').read_text()
s=new.replace((var/'role.md').read_text(),(var/'direct.md').read_text())
(var/'direct_full.md').write_text(s)
for name,path in [('clay',base/'extra_cases.json'), ('lemon',Path('tests/dm/scenes.json')), ('basil',Path('tests/dm/scenes.json'))]:
    inp=s+'\n---\n\n# 本次分立片段\n'
    cases=json.loads(path.read_text())
    if name=='basil':
        cases.sort(key=lambda c:'VFGRDKPU'.index(c['id']))
    for c in cases:
        inp+=f"\n## {c['id']}\n{c['scene']}\n{c['event']}\n"
    (base/'input'/f'{name}.md').write_text(inp)
path=base/'extra_key.json'
names=json.loads(path.read_text())
names['clay']=[1,'F']
path.write_text(json.dumps(names))
