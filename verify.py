"""Check the published observations. A mismatch on newer builds warrants review."""
import json
from pathlib import Path
from collections import Counter

def rows(name):
    return [json.loads(line) for line in Path(name).read_text().splitlines()]
claw=rows('claw.jsonl')
graph=rows('repeated.jsonl')
assert len(claw)==15 and len(graph)==45
assert Counter(x['mode'] for x in claw)==dict(control=5,wired=5,disconnected=5)
for row in claw:
    events={k:(t,v) for k,t,v in row['events']}
    assert ('B' in events)==(row['mode']!='wired')
    assert events['released'][1] is False
    if row['mode']!='control':
        assert events['abort'][0]<=events['result'][0]<events['A finished'][0]<=events['attempt B'][0]
        assert events['cleanup'][1] and events['before release'][1]
        assert events['result'][1]=='error'
        if row['mode']=='wired':assert events['B rejected'][1]=='AbortError'
assert Counter((x['mode'],x['path']) for x in graph)=={(m,p):5 for m in ['sync','async','exit'] for p in ['control','fresh','resume']}
for r in graph:
    assert (r['status']=='invalid_history')==(r['path']=='fresh')
    assert r['log'].count('fast')==1+int(r['path']=='resume' and r['mode']=='exit')
    assert r['log'].count('commit')==int(r['path']!='fresh')
    if r['path']!='control':
        assert r['missing']==(['fast','slow'] if r['mode']=='exit' else ['slow'])
print('Verified 60 trials across 12 cases')
