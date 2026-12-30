import json
from pathlib import Path
base=Path(__file__).parent
var=base/'variant'
td=Path('tests/dm')
def rd(p): return json.loads(p.read_text())
def write(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
cases=rd(td/'scenes.json')[:8]
attrs=rd(base/'extra_config.json')
tags=dict(zip('PGUKRVDF',['冲击','冲击','核对','核对','迫近','核对','待骰','结算']))
for c in cases:
    c['phase']=tags[c['id']]
    c['now']=rd(var/'hands.json')[c['id']]
for c in rd(base/'extra_cases.json'):
    c['phase'],c['now']=attrs[c['id']]
    cases.append(c)
write(td/'scenes.json',cases)
orig=(var/'original.md').read_text()
def span(txt,a,b): return txt[txt.index(a):txt.index(b)]
data={
 'before':orig[:orig.index('### 一次检定管到哪一句')].splitlines(keepends=True),
 'common':span(orig,'### 一次检定管到哪一句','例如，守卫正要').splitlines(keepends=True),
 'old_example':span(orig,'例如，守卫正要','## 失败后').splitlines(keepends=True),
 'after':orig[orig.index('## 失败后'):].splitlines(keepends=True),
 'short_example':(var/'short.md').read_text()+'\n',
 'motive':(var/'role.md').read_text().splitlines(keepends=True)+['\n'],
 'branch':(var/'direct.md').read_text().splitlines(keepends=True)+['\n'],
 'brief':rd(var/'tips.json'),
 'phase':rd(var/'phases.json')}
write(td/'prompts.json',data)
