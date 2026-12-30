import json
from pathlib import Path
base=Path('.local/dm-lab')
s=(base/'variant/refined.md').read_text()
a=s.index('- **刚听到切身消息。**')
b=s.index('- **到了要核实',a)
s=s[:a]+'''- **突如其来的消息打断了正在做的事。** 把第一反应和事后查证分开。先处理眼前会失去的人或物、迫在眉睫的危险，或一次情绪冲击。若他本来没在查案，先别让他立即考问口供。尤其是刚遭丧失的人，话可以说给亲人、同伴或自己听，也可以一句都说不出来。让职业、牵挂或脾气留在一个具体举动里。当现场已有值得玩家回应的变化，停在这一刻。只有答案马上决定如何行动、或问题本身就是他切身的诉求时，才现在开口问。
'''+s[b:]
(base/'variant/urgent.md').write_text(s)
attrs={c['id']:c for c in json.loads(Path('tests/dm/scenes.json').read_text())}
for label,order in [('west','PGUKRVDFTLHZ'),('east','VFGRDKPUZHLT')]:
    inp=s+'\n---\n\n# 本次分立片段\n'
    for key in order:
        c=attrs[key]
        inp+=f"\n## {key}\n{c['scene']}\n{c['event']}\n"
    (base/'input'/(label+'.md')).write_text(inp)
