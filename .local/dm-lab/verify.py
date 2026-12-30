from pathlib import Path
import json,sys,re
sys.path.insert(0,'tests/dm')
import replay
lab=Path('.local/dm-lab')
arms=json.loads((lab/'key.json').read_text())
arms.update({'basil':[2,'F'],'lemon':[1,'F'],'final':[1,'F1'],'reverse':[2,'F1'],'west':[1,'F2'],'east':[2,'F2']})
arms.update({name:[3,a] for name,(_,a) in json.loads((lab/'extra_key.json').read_text()).items()})
responses=replay.read_responses()
for name,(batch,a) in arms.items():
    assert (lab/'input'/(name+'.md')).read_text()==replay.prompt(a,batch),name
    assert json.loads((lab/'out'/(name+'.json')).read_text())=={row['scene']:row['reply'] for row in responses if row['batch']==batch and row['variant']==a}
print('exact prompt replay verified:',len(arms))
print('raw text verified:',len(responses))
for p in [Path('design/DM主持对照试验.md'),Path('skills/dnd-dm/SKILL.md'),*Path('tests/dm').glob('*.*')]:
    s=p.read_text()
    assert s.endswith('\n') and all(line.rstrip()==line for line in s.splitlines()),p
    if p.suffix=='.md':
        for path in re.findall(r'\]\(([^)]+)\)',s):
            assert (p.parent/path.split('#')[0]).is_file(),path
print('whitespace and relative links OK')
