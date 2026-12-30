from pathlib import Path
import json
base=Path('.local/dm-lab')
td=Path('tests/dm')
def read(p): return json.loads(p.read_text())
snaps=read(td/'prompts.json')
for name,file in [('F1','refined'),('F2','urgent')]:
    text=(base/f'variant/{file}.md').read_text()
    snaps[name]=text[text.index('### 先弄清这个人下一刻想做什么'):text.index('### 一次检定管到哪一句')].splitlines(keepends=True)
(td/'prompts.json').write_text(json.dumps(snaps,ensure_ascii=False,indent=2)+'\n')
rows=[json.loads(l) for l in (td/'responses.jsonl').read_text().splitlines()]
rows=[row for row in rows if row['variant'] not in ('F1','F2')]
for label,v,b in [('final','F1',1),('reverse','F1',2),('west','F2',1),('east','F2',2)]:
    for id,reply in read(base/'out'/(label+'.json')).items():
        rows.append(dict(batch=b,scene=id,variant=v,reply=reply,ratings=[],rank=[None,None]))
(td/'responses.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows))
