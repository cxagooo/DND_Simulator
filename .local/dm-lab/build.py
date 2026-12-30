from pathlib import Path
import json, random
base=Path(__file__).parent
var=base/'variant'
old=(var/'original.md').read_text()
new=old[:old.index('例如，守卫正要')]+(var/'short.md').read_text()+'\n'+old[old.index('## 失败后'):]
new=new.replace('### 一次检定管到哪一句',(var/'role.md').read_text()+'\n### 一次检定管到哪一句')
(var/'new.md').write_text(new)
tips=json.loads((var/'tips.json').read_text())
codes=dict(zip('PGUKRVDF',['冲击','冲击','核对','核对','迫近','核对','待骰','结算']))
cases=json.loads(Path('tests/dm/scenes.json').read_text())
order=['PGUKRVDF','VFGRDKPU']
keys={}
for n,letters in enumerate([['jade','iris','pine','fig'],['cedar','lime','quartz','sand']]):
    for a,label in zip('ABCD',letters):
        keys[label]=[n+1,a]
        s=(new if a in 'BD' else old)+'\n---\n\n# 本次分立片段\n'
        for id in order[n]:
            case=next(c for c in cases if c['id']==id)
            s+=f"\n## {id}\n{case['scene']}\n{case['event']}\n"
            if a in 'CD':
                s+='当场主持提示　'+tips[codes[id]]+'\n'
        (base/'input'/f'{label}.md').write_text(s)
(base/'key.json').write_text(json.dumps(keys))
phases=json.loads((var/'phases.json').read_text())
hands=json.loads((var/'hands.json').read_text())
for n,label in enumerate(['olive','mint']):
    keys[label]=[n+1,'E']
    s=new+'\n---\n\n# 本次分立片段\n'
    for id in order[n]:
        case=next(c for c in cases if c['id']==id)
        s+=f"\n## {id}\n{case['scene']}\n{case['event']}\n"
        s+='当事人此刻　'+hands[id]+'\n当场主持提示　'+phases[codes[id]]+'\n'
    (base/'input'/f'{label}.md').write_text(s)
(base/'key.json').write_text(json.dumps(keys))
