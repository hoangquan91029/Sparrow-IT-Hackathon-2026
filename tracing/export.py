"""Pack local traces into lazily loaded files usable via file://, without an API."""
import os,json,math,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT);sys.path.insert(0,str(ROOT))
from geometry import validate,area
OUT=ROOT/'web-trace/data'
def read(p):
    return json.loads(p.read_bytes())
def dumps(x):return json.dumps(x,separators=(',',':'),allow_nan=False,ensure_ascii=False)
def pose(z):
    t=z['transformation']
    assert not t.get('reflected')
    return [z['item_id'],t['rotation'],*t['translation']]
def snap(f,phase):
    s=read(f)
    return [phase,None,s['strip_width'],[pose(z) for z in s['layout']['placed_items']]]
def block(dir,b,record):
    r=dir/b['folder']
    start=snap(r/'initial.json','Start')
    final=snap(r/'solution.json','Final')
    tries=[];frames=[];placements=[];history=[]
    for line in (r/'log.txt').read_text().splitlines():
        token,_,body=line.partition(' ')
        if token=='BOUNDARY': probes=int(body)
        elif token=='TRY':
            i,width,ev,loss=json.loads(body)
            tries.append([i,width,ev,loss,probes])
        elif token=='PLACE':placements.append(pose(json.loads(body)))
        elif token=='FRAME':
            phase,t,w,items=json.loads(body)
            frames.append([phase,t,w,[[a[0]]+[round(x,7) for x in a[1:]] for a in map(pose,items)]])
        elif token.replace('.','').isdigit():
            stage,width,density=body.split()
            history.append([float(token),stage,float(width)])
    if record:
        assert placements==start[3],(r,len(placements))
        assert [x[0] for x in tries if x[3] is not None]==[x[0] for x in placements]
        assert frames[-1][0]=='Final'
        frames=frames[1:-1]
    return dict(init=start[3],iw=start[2],tries=tries,frames=frames+[final],log=history,
        seconds=b['seconds'],width=b['width'],density=b['density'])
def pack_final(out,pieces):
    # Compress each rigid ring to its pose. Verify ALL vertices before publishing.
    result=[];err=0
    for z in out['placements']:
        idx,p,far=pieces[z['piece_id']]
        q=z['vertices']
        x,y=p[0];X,Y=q[0]
        dx,dy=p[far][0]-x,p[far][1]-y
        ux,uy=q[far][0]-X,q[far][1]-Y
        angle=round(math.degrees(math.atan2(dx*uy-dy*ux,dx*ux+dy*uy)),10)
        c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
        tx=round(X-c*x+s*y,9);ty=round(Y-s*x-c*y,9)
        for (a,b),(u,v) in zip(p,q,strict=True):
            err=max(err,math.hypot(c*a-s*b+tx-u,s*a+c*b+ty-v))
        result.append([idx,angle,tx,ty,z['set_id']])
    assert err<1e-7
    return result,err

def export(spec):
    group,key=spec
    name='set_'+key
    data=read(ROOT/'data/train'/(name+'.json'))
    base=ROOT/'results'/group/name
    d=dict(key=key,group=group,parts=data['pieces'],L=data['L'],W=data['W'])
    pieces={}
    for i,p in enumerate(data['pieces']):
        v=p['vertices'];x,y=v[0]
        pieces[p['id']]=i,v,max(range(len(v)),key=lambda j:math.hypot(v[j][0]-x,v[j][1]-y))
    e=0;frames=0;attempts=0
    for mode in 'AD':
        root=base/mode
        m=read(root/'metrics.json')
        check=read(root/'verified.json')
        out=read(root/'result.json')
        if group=='recorded':
            v=validate(data,out)
            assert v['n']==m['n'] and v['gap']>=1
        assert m['n']==check['n'] and m['n']*sum(p['quantity'] for p in data['pieces'])==len(out['placements'])
        blocks=[block(root,m['blocks'][str(k)],group=='recorded') for k in range(1,4)]
        for k,b in enumerate(blocks):
            assert len(b['init'])==sum(p['quantity'] for p in data['pieces'])*(k+1)
            assert all(len(f[3])==len(b['init']) for f in b['frames'])
            frames+=len(b['frames']);attempts+=len(b['tries'])
        poses,err=pack_final(out,pieces)
        e=max(e,err)
        d[mode]=dict(blocks=blocks,poses=poses,choice=m['choice'],n=m['n'],gap=m['gap'],wall=check['wall'],
                     events=m['events'],util=m['utilization'],waste=m['WA'])
        if mode=='D':
            hints=read(root/m['blocks']['1']['folder']/'hints.json')
            for p,h in zip(data['pieces'],hints['items']):
                p.update({k:h[k] for k in ('priority','straightness','angles','longest')})
                p['area']=area(p)
    folder=OUT/group;folder.mkdir(exist_ok=True,parents=True)
    (folder/(key+'.js')).write_text('window.sparrowData('+dumps(d)+');')
    return e,frames,attempts

if __name__=='__main__':
    groups={}
    for group in ('recorded','standard','train1000'):
        keys=sorted(p.name[-6:] for p in Path('results',group).glob('set_*') if (p/'D'/'verified.json').exists())
        assert len(keys)==(1000 if group=='train1000' else 12),(group,len(keys))
        groups[group]=keys
        with ProcessPoolExecutor(max_workers=6) as pool:
            stats=list(pool.map(export,[(group,k) for k in keys],chunksize=4))
        print(group,len(keys),'max error',max(x[0] for x in stats),'frames',sum(x[1] for x in stats),'attempts',sum(x[2] for x in stats),flush=True)
    (OUT/'index.js').write_text('window.sparrowIndex='+dumps(groups)+';')
