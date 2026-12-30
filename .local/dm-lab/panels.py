from pathlib import Path
import random,json
base=Path(__file__).parent
def rd(path): return json.loads(path.read_text())
sets=rd(base/'key.json')
sets.update({'lemon':[1,'F'],'basil':[2,'F']})
cases=rd(Path('tests/dm/scenes.json'))
extra=rd(base/'extra_cases.json')
out={i:rd(base/'out'/(i+'.json')) for i in sets}
for label in rd(base/'extra_key.json'):
    out[label]=rd(base/'out'/(label+'.json'))
for j in [1,2]:
    rng=random.Random(8456+j)
    labels={}
    blocks=[]
    for n in (1,2,3):
        for c in (cases if n!=3 else extra):
            if c['id'] in 'DF':continue
            options=[(i,a) for i,(r,a) in (rd(base/'extra_key.json') if n==3 else sets).items() if n==3 or r==n]
            rng.shuffle(options)
            blocks.append((c,n,options))
    rng.shuffle(blocks)
    inp="""你在评选中文桌游 DM 的现场回应。每题数个候选来自不同场次。请按玩家听见的实际效果选择最合适的两个版本。不要给通用及格分，直接比较它们的细微差别。只读这些文字。
优先避免视角、事实和行动权错误。再比较人物眼下最关心什么，行为能否自然解释，是否顺应刚才的动作、情绪和可用时间。台词和举动是否符合此人，下一步是否给玩家有意义的介入机会。无需处处说话，追问也可以有力。切勿因为提问或不提问、长短、戏剧性而默认好坏。有多个可信做法时选最符合这个场景的人物与压力的。个别表述风格按口语理解。每题独立，允许同一场景不同回答各有亮点。
"""
    for b,(c,n,options) in enumerate(blocks,1):
        id=c['id']
        inp+=f"\n第{b}题\n"+c['scene']+'\n'+c['event']+'\n'
        labels[str(b)]=[n,id,[a for i,a in options]]
        for k,(i,a) in enumerate(options,1):
            inp+=f'\n【{k}】'+out[i][id]+'\n'
    (base/f'judge/panel{j}.md').write_text(inp)
    (base/f'panel{j}_map.json').write_text(json.dumps(labels))
