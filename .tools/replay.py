import json
from pathlib import Path
from tiling import read_tile,plans,validate,emit
r=Path('results/train1000/set_000231/A')
d=json.loads(Path('data/train/set_000231.json').read_text())
m=json.loads((r/'metrics.json').read_text())
tiles=[read_tile(d,int(k),json.loads((r/b['folder']/'solution.json').read_text())) for k,b in m['blocks'].items()]
for n,p,x in plans(tiles,d):
 try:print(n,x,validate(d,emit(p))['gap'])
 except ValueError as e:print(n,x,e)
